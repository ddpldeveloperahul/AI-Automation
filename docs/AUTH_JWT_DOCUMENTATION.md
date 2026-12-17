# Complete JWT Authentication & User Management Documentation

This document describes the complete JWT (JSON Web Token) authentication, registration, password recovery, and token refresh system implemented for the AI Marketing Automation platform.

---

## 1. Overview & Architecture

* **Authentication Standard:** RFC 7519 JSON Web Token (`rest_framework_simplejwt`)
* **Token Lifetime:**
  * **Access Token:** 2 Hours (`Bearer <token>`)
  * **Refresh Token:** 7 Days (With Token Rotation & Automatic Blacklisting)
* **Encryption Algorithm:** HMAC-SHA256 (`HS256`)
* **Security Guardrails:**
  * Automatic refresh token blacklisting on logout.
  * Dual-mode login support (users can log in with **Username** OR **Email**).
  * Cryptographically secure, time-limited password reset tokens (`django.contrib.auth.tokens.default_token_generator`).
  * Passwords hashed using PBKDF2 with SHA-256 (Django default).

---

## 2. Web UI Pages (For Browser Users)

| Web Page | URL | Description |
| :--- | :--- | :--- |
| **Login** | [`/auth/login/`](http://localhost:8000/auth/login/) | Glassmorphic login page with show/hide password and localStorage JWT storage. |
| **Sign Up** | [`/auth/signup/`](http://localhost:8000/auth/signup/) | New account registration page with automatic JWT issue and dashboard redirect. |
| **Forgot Password** | [`/auth/forgot-password/`](http://localhost:8000/auth/forgot-password/) | Form to request a secure password reset link sent via email. |
| **Reset Password** | [`/auth/reset-password/`](http://localhost:8000/auth/reset-password/) | Page to enter new password using secure `uidb64` and `token` parameters. |

---

## 3. Complete REST API Reference

### 3.1 Signup / Registration
* **Endpoint:** `POST /api/auth/signup/` (or `/api/auth/register/`)
* **Permissions:** Public (`AllowAny`)
* **Request Body:**
  ```json
  {
    "username": "johndoe",
    "email": "john@example.com",
    "first_name": "John",
    "last_name": "Doe",
    "password": "StrongPassword123!",
    "confirm_password": "StrongPassword123!"
  }
  ```
* **Success Response (201 Created):**
  ```json
  {
    "success": true,
    "message": "User registered successfully.",
    "user": {
      "id": 2,
      "username": "johndoe",
      "email": "john@example.com",
      "first_name": "John",
      "last_name": "Doe",
      "is_staff": false,
      "is_active": true,
      "date_joined": "2026-11-18T05:10:00Z"
    },
    "tokens": {
      "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "token_type": "Bearer",
      "expires_in": 7200
    }
  }
  ```

---

### 3.2 Login
* **Endpoint:** `POST /api/auth/login/`
* **Permissions:** Public (`AllowAny`)
* **Features:** Supports either **Username** or **Email** in the `username` field.
* **Request Body:**
  ```json
  {
    "username": "john@example.com",
    "password": "StrongPassword123!"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "message": "Login successful.",
    "user": {
      "id": 2,
      "username": "johndoe",
      "email": "john@example.com",
      "first_name": "John",
      "last_name": "Doe"
    },
    "tokens": {
      "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "token_type": "Bearer",
      "expires_in": 7200
    }
  }
  ```

---

### 3.3 Refresh Access Token
* **Endpoint:** `POST /api/auth/token/refresh/`
* **Permissions:** Public (`AllowAny`)
* **Request Body:**
  ```json
  {
    "refresh": "<refresh_token_here>"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
  }
  ```

---

### 3.4 Current Authenticated User (`/me`)
* **Endpoint:** `GET /api/auth/me/`
* **Permissions:** Authenticated (`IsAuthenticated`)
* **Headers:**
  ```http
  Authorization: Bearer <access_token>
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "user": {
      "id": 2,
      "username": "johndoe",
      "email": "john@example.com",
      "first_name": "John",
      "last_name": "Doe",
      "is_staff": false,
      "date_joined": "2026-11-18T05:10:00Z"
    }
  }
  ```

---

### 3.5 Forgot Password (Request Reset Link)
* **Endpoint:** `POST /api/auth/forgot-password/`
* **Permissions:** Public (`AllowAny`)
* **Request Body:**
  ```json
  {
    "email": "john@example.com"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "message": "If an account with this email exists, a password reset link has been sent.",
    "data": {
      "uidb64": "Mg",
      "token": "d7k61b-9a8b7c6d5e4f3a2b1c",
      "reset_url": "http://localhost:8000/auth/reset-password/?uidb64=Mg&token=d7k61b-9a8b7c6d5e4f3a2b1c"
    }
  }
  ```

---

### 3.6 Reset Password (Confirm New Password)
* **Endpoint:** `POST /api/auth/reset-password/`
* **Permissions:** Public (`AllowAny`)
* **Request Body:**
  ```json
  {
    "uidb64": "Mg",
    "token": "d7k61b-9a8b7c6d5e4f3a2b1c",
    "new_password": "NewStrongPassword456!",
    "confirm_password": "NewStrongPassword456!"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "message": "Password has been reset successfully. You can now log in.",
    "tokens": {
      "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    }
  }
  ```

---

### 3.7 Change Password (Logged-in User)
* **Endpoint:** `POST /api/auth/change-password/`
* **Permissions:** Authenticated (`IsAuthenticated`)
* **Headers:**
  ```http
  Authorization: Bearer <access_token>
  ```
* **Request Body:**
  ```json
  {
    "old_password": "StrongPassword123!",
    "new_password": "BrandNewPassword789!",
    "confirm_password": "BrandNewPassword789!"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "message": "Password updated successfully.",
    "tokens": {
      "access": "...",
      "refresh": "..."
    }
  }
  ```

---

### 3.8 Logout (Blacklist Refresh Token)
* **Endpoint:** `POST /api/auth/logout/`
* **Permissions:** Public (`AllowAny`)
* **Request Body:**
  ```json
  {
    "refresh": "<refresh_token_here>"
  }
  ```
* **Success Response (200 OK):**
  ```json
  {
    "success": true,
    "message": "Logged out successfully. Refresh token blacklisted."
  }
  ```

---

## 4. Frontend & Postman Quick Start

### Making Authenticated Requests:
Whenever calling protected endpoints (e.g. `/api/auth/me/` or `/api/auth/change-password/`), include the access token in the `Authorization` header:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```
