from django.shortcuts import render,redirect
from  .models import *
from django.contrib.auth import authenticate, login,logout
from django.contrib.auth.models import User
from home.models import CustomUser
from compliance.models import UserProfile
from django.contrib import messages
from django.shortcuts import render, redirect


# Create your views here.
def home(request):
    return render(request, 'home/home.html')

def about(request):
    return render(request, 'home/about.html')

def contact(request):
    return render(request, 'home/contact.html')

def registerpage(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name')
        last_name= request.POST.get('last_name')
        email = request.POST.get('email')
        location = request.POST.get("location") or ''
        role = request.POST.get('role') or UserProfile.ROLE_CITIZEN
        ward_code = request.POST.get('ward_code') or ''
        password = request.POST.get('password')
        
        if not username or not password:
            messages.error(request, 'Username and password are required.')
            return redirect('register')

        # Check if username is already taken
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username is already taken.')
            return redirect('register')
        
        user = CustomUser.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            location=location,
            password=password,
        )
        user.save()
        valid_roles = {c[0] for c in UserProfile.ROLE_CHOICES}
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role if role in valid_roles else UserProfile.ROLE_CITIZEN
        profile.ward_code = ward_code
        profile.save()
        
        messages.success(request, 'Registration successful. You can now login.')
        return redirect('login')
    
    return render(request, 'home/register.html')


def loginpage(request):
    if request.method=='POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request,'Welcome Again!!')
            return redirect('home')  # Redirect to home page after successful login
        else:
            messages.error(request, 'Username or password is incorrect.')
    return render(request, 'home/login.html')

def logoutpage(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')

def open_powerbi(request):
    return render(request,"home/powerbi.html")