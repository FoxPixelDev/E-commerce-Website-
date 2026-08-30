from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Listing, Bid, Comment, Category
from .forms import ListingForm, BidForm, CommentForm
from .models import User


def index(request):
    listings = Listing.objects.filter(active=True)
    return render(request, "auctions/index.html", {"listings": listings})


def login_view(request):
    if request.method == "POST":

        # Attempt to sign user in
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)

        # Check if authentication successful
        if user is not None:
            login(request, user)
            return HttpResponseRedirect(reverse("index"))
        else:
            return render(request, "auctions/login.html", {
                "message": "Invalid username and/or password."
            })
    else:
        return render(request, "auctions/login.html")


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse("index"))


def register(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]

        # Ensure password matches confirmation
        password = request.POST["password"]
        confirmation = request.POST["confirmation"]
        if password != confirmation:
            return render(request, "auctions/register.html", {
                "message": "Passwords must match."
            })

        # Attempt to create new user
        try:
            user = User.objects.create_user(username, email, password)
            user.save()
        except IntegrityError:
            return render(request, "auctions/register.html", {
                "message": "Username already taken."
            })
        login(request, user)
        return HttpResponseRedirect(reverse("index"))
    else:
        return render(request, "auctions/register.html")

@login_required
def create_listing(request):
    if request.method == "POST":
        form = ListingForm(request.POST)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.creator = request.user
            listing.save()
            return redirect("listing", listing_id=listing.id)
    else:
        form = ListingForm()
    return render(request, "auctions/create.html", {"form": form})


def listing_page(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    in_watchlist = False
    if request.user.is_authenticated:
        in_watchlist = listing.watched_by.filter(user=request.user).exists()

    context = {
        "listing": listing,
        "in_watchlist": in_watchlist,
        "bid_form": BidForm(),
        "comment_form": CommentForm(),
        "comments": listing.comments.all(),
        "is_creator": request.user == listing.creator if request.user.is_authenticated else False,
    }

    if not listing.active and listing.winner:
        context["won"] = (request.user == listing.winner)

    return render(request, "auctions/listing.html", context)


@login_required
def place_bid(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    form = BidForm(request.POST)
    error = None
    if form.is_valid():
        amount = form.cleaned_data["amount"]
        if amount >= listing.starting_bid and amount > listing.current_price():
            Bid.objects.create(listing=listing, bidder=request.user, amount=amount)
        else:
            error = "Your bid must be at least the starting bid and higher than the current price."
    else:
        error = "Invalid bid amount."

    context = {
        "listing": listing,
        "in_watchlist": listing.watched_by.filter(user=request.user).exists(),
        "bid_form": BidForm(),
        "comment_form": CommentForm(),
        "comments": listing.comments.all(),
        "is_creator": request.user == listing.creator,
        "error": error,
    }
    return render(request, "auctions/listing.html", context)


@login_required
def toggle_watchlist(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    entry = listing.watched_by.filter(user=request.user)
    if entry.exists():
        entry.delete()
    else:
        listing.watched_by.create(user=request.user)
    return redirect("listing", listing_id=listing_id)


@login_required
def add_comment(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.listing = listing
            comment.author = request.user
            comment.save()
    return redirect("listing", listing_id=listing_id)


@login_required
def close_listing(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)
    if request.user == listing.creator:
        top_bid = listing.bids.order_by("-amount").first()
        if top_bid:
            listing.winner = top_bid.bidder
        listing.active = False
        listing.save()
    return redirect("listing", listing_id=listing_id)


@login_required
def watchlist(request):
    listings = Listing.objects.filter(watched_by__user=request.user)
    return render(request, "auctions/watchlist.html", {"listings": listings})


def categories(request):
    all_categories = Category.objects.all()
    return render(request, "auctions/categories.html", {"categories": all_categories})


def category_listings(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    listings = Listing.objects.filter(category=category, active=True)
    return render(request, "auctions/category_listings.html", {
        "category": category,
        "listings": listings
    })