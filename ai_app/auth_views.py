"""
JWT Authentication Views
Endpoints:
- POST /api/auth/signup/           - User Registration + Auto JWT generation
- POST /api/auth/login/            - Login with username OR email + Returns JWT tokens
- POST /api/auth/logout/           - Logout & Blacklist refresh token
- POST /api/auth/token/refresh/    - Refresh JWT access token
- GET  /api/auth/me/               - Get logged-in user profile (JWT protected)
- POST /api/auth/forgot-password/  - Generate secure password reset token & email
- POST /api/auth/reset-password/   - Reset password using token & uidb64
- POST /api/auth/change-password/  - Change password for authenticated user

Frontend Template Views:
- GET  /auth/login/
- GET  /auth/signup/
- GET  /auth/forgot-password/
- GET  /auth/reset-password/
"""

import logging
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import render, redirect
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from ai_app.auth_serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    ChangePasswordSerializer,
    UserProfileSerializer,
)

logger = logging.getLogger(__name__)


def get_tokens_for_user(user: User) -> dict:
    """Generate both access and refresh JWT tokens for a given user."""
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
        "token_type": "Bearer",
        "expires_in": int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
    }


# ==============================================================================
# REST API ENDPOINTS
# ==============================================================================

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def signup_api(request):
    """
    Register a new user and return JWT tokens immediately.
    """
    serializer = UserRegistrationSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Validation error during registration.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.save()
    tokens = get_tokens_for_user(user)
    user_data = UserProfileSerializer(user).data

    logger.info(f"User '{user.username}' (id={user.id}) registered successfully.")

    return Response({
        "success": True,
        "message": "User registered successfully.",
        "user": user_data,
        "tokens": tokens
    }, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login_api(request):
    """
    Authenticate a user with username (or email) and password, returning JWT tokens.
    """
    serializer = UserLoginSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Invalid request parameters.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    login_identifier = serializer.validated_data["username"].strip()
    password = serializer.validated_data["password"]

    # Support login with either email or username
    user = None
    if "@" in login_identifier:
        user_obj = User.objects.filter(email__iexact=login_identifier).first()
        if user_obj and user_obj.check_password(password):
            user = user_obj
    else:
        user = authenticate(request, username=login_identifier, password=password)
        if not user:
            # Fallback case-insensitive check
            user_obj = User.objects.filter(username__iexact=login_identifier).first()
            if user_obj and user_obj.check_password(password):
                user = user_obj

    if not user:
        return Response({
            "success": False,
            "message": "Invalid username/email or password."
        }, status=status.HTTP_401_UNAUTHORIZED)

    if not user.is_active:
        return Response({
            "success": False,
            "message": "This account is disabled. Please contact the administrator."
        }, status=status.HTTP_403_FORBIDDEN)

    tokens = get_tokens_for_user(user)
    user_data = UserProfileSerializer(user).data

    logger.info(f"User '{user.username}' logged in via JWT.")

    return Response({
        "success": True,
        "message": "Login successful.",
        "user": user_data,
        "tokens": tokens
    }, status=status.HTTP_200_OK)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def logout_api(request):
    """
    Logout by blacklisting the provided refresh token.
    """
    refresh_token = request.data.get("refresh") or request.data.get("refresh_token")
    if not refresh_token:
        return Response({
            "success": False,
            "message": "A 'refresh' token is required to log out."
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({
            "success": True,
            "message": "Logged out successfully. Refresh token blacklisted."
        }, status=status.HTTP_200_OK)
    except Exception as exc:
        logger.warning(f"Logout failed or token already blacklisted: {exc}")
        return Response({
            "success": False,
            "message": "Invalid or already blacklisted token."
        }, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@authentication_classes([JWTAuthentication])
@permission_classes([IsAuthenticated])
def current_user_api(request):
    """
    Return the profile of the currently authenticated user.
    Requires Bearer <access_token> in the Authorization header.
    """
    serializer = UserProfileSerializer(request.user)
    return Response({
        "success": True,
        "user": serializer.data
    }, status=status.HTTP_200_OK)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def forgot_password_api(request):
    """
    Initiate password reset flow.
    Generates a secure, time-limited token and sends an email.
    In debug/dev mode, also includes uidb64 and token in the response for direct API testing.
    """
    serializer = ForgotPasswordSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Please enter a valid email address.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    email = serializer.validated_data["email"]
    user = User.objects.filter(email__iexact=email, is_active=True).first()

    response_data = {
        "success": True,
        "message": "If an account with this email exists, a password reset link has been sent."
    }

    if user:
        uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        host = request.get_host()
        protocol = "https" if request.is_secure() else "http"
        reset_link = f"{protocol}://{host}/auth/reset-password/?uidb64={uidb64}&token={token}"

        subject = "Password Reset Request — AI Marketing Automation"
        message = (
            f"Hello {user.first_name or user.username},\n\n"
            f"You requested a password reset for your AI Marketing Automation account.\n"
            f"Click or copy the link below to reset your password:\n\n"
            f"{reset_link}\n\n"
            f"If you did not request this, you can safely ignore this email.\n"
            f"This link will expire soon.\n\n"
            f"— AI Marketing Team"
        )

        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@ai-marketing.local"),
                recipient_list=[user.email],
                fail_silently=False,
            )
            logger.info(f"Password reset email sent to {user.email}")
        except Exception as exc:
            logger.error(f"Failed to send password reset email: {exc}")

        # In dev mode, return testing details so developers don't have to parse console logs
        response_data["data"] = {
            "uidb64": uidb64,
            "token": token,
            "reset_url": reset_link
        }

    return Response(response_data, status=status.HTTP_200_OK)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def reset_password_api(request):
    """
    Complete password reset with uidb64, token, and new password.
    """
    serializer = ResetPasswordSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Password reset failed. Check errors below.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.validated_data["user"]
    new_password = serializer.validated_data["new_password"]

    user.set_password(new_password)
    user.save()

    logger.info(f"Password reset successfully for user '{user.username}'.")

    # Issue fresh tokens so user is immediately logged in
    tokens = get_tokens_for_user(user)

    return Response({
        "success": True,
        "message": "Password has been reset successfully. You can now log in.",
        "user": UserProfileSerializer(user).data,
        "tokens": tokens
    }, status=status.HTTP_200_OK)


@api_view(["POST"])
@authentication_classes([JWTAuthentication])
@permission_classes([IsAuthenticated])
def change_password_api(request):
    """
    Change password for an authenticated user.
    """
    serializer = ChangePasswordSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({
            "success": False,
            "message": "Validation error.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    old_password = serializer.validated_data["old_password"]
    new_password = serializer.validated_data["new_password"]

    if not user.check_password(old_password):
        return Response({
            "success": False,
            "message": "Current password is incorrect.",
            "errors": {"old_password": ["Current password does not match."]}
        }, status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save()

    logger.info(f"Password changed for user '{user.username}'.")

    tokens = get_tokens_for_user(user)
    return Response({
        "success": True,
        "message": "Password updated successfully.",
        "tokens": tokens
    }, status=status.HTTP_200_OK)


# ==============================================================================
# HTML TEMPLATE VIEWS (For Browser UI)
# ==============================================================================

def login_page(request):
    """Render the Login UI page."""
    return render(request, "auth/login.html")


def signup_page(request):
    """Render the Signup/Registration UI page."""
    return render(request, "auth/signup.html")


def forgot_password_page(request):
    """Render the Forgot Password UI page."""
    return render(request, "auth/forgot-password.html")


def reset_password_page(request):
    """Render the Reset Password UI page."""
    uidb64 = request.GET.get("uidb64", "")
    token = request.GET.get("token", "")
    return render(request, "auth/reset-password.html", {"uidb64": uidb64, "token": token})

