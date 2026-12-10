import { formatBook } from "../utils/formatters";

const API_BASE_URL = "/api";

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function authRequest(path, body) {
  const response = await fetch(`${API_BASE_URL}/auth/${path}`, {
    method: body === undefined ? "GET" : "POST",
    credentials: "include",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();

  if (!response.ok) {
    throw new ApiError(
      data.message || `Authentication request failed (HTTP ${response.status}).`,
      response.status,
    );
  }

  return data;
}

export async function loginApi(username, password) {
  const data = await authRequest("login", { username, password });
  return data.user;
}

export function googleLoginApi(idToken) {
  return authRequest("google", { id_token: idToken });
}

export async function accountSetupApi(accountSetupToken, username, password) {
  const data = await authRequest("account-setup", {
    account_setup_token: accountSetupToken,
    username,
    password,
  });
  return data.user;
}

export async function getCurrentUserApi() {
  try {
    const data = await authRequest("me");
    return data.user;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function logoutApi() {
  return authRequest("logout", {});
}

// Returns all books from DB
export async function fetchBooksFromApi() {
  const response = await fetch(`${API_BASE_URL}/books`);
  if (!response.ok) {
    throw new Error(`Could not load books (HTTP ${response.status}).`);
  }

  const data = await response.json();
  if (!Array.isArray(data)) {
    throw new Error("The books API returned an unexpected response.");
  }

  return data.map(formatBook);
}

// Given parameters, return object storing exact matches and alternative matches
export async function searchBooksApi(params) {
  const response = await fetch(`${API_BASE_URL}/books/search?${params.toString()}`);
  if (!response.ok) {
    throw new Error("Failed to fetch search results from the server.");
  }

  const data = await response.json();
  return {
    exact_matches: (data.exact_matches || []).map(formatBook),
    alternative_matches: (data.alternative_matches || []).map(formatBook),
  };
}

export async function submitReviewApi(isbn, rating, comment) {
  const response = await fetch(`${API_BASE_URL}/reviews`, {
    method: "POST",
    credentials: "include", // Crucial for sending the session cookie!
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ isbn, rating, comment }),
  });
  
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Failed to submit review.");
  }
  return data;
}

export async function checkHealthApi() {
  const response = await fetch(`${API_BASE_URL}/health`);
  if (!response.ok) {
    throw new Error();
  }
  const data = await response.json();
  return data.message || "Online";
}

export async function fetchBookReviewsApi(isbn) {
  const response = await fetch(`${API_BASE_URL}/books/${isbn}/reviews`);
  if (!response.ok) {
    throw new Error("Failed to load reviews for this book.");
  }
  return response.json();
}

/**
 * Fetch all reviews posted by the currently logged-in user.
 */
export async function fetchUserReviewsApi() {
  const response = await fetch(`${API_BASE_URL}/user/reviews`, {
    method: "GET",
    credentials: "include", // Required to send the smartbase_session cookie
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.message || "Failed to load your reviews.");
  }

  return response.json();
}

async function favoriteRequest(method, isbn) {
  const path = isbn
    ? `/user/favorites/${encodeURIComponent(isbn)}`
    : "/user/favorites";
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    credentials: "include",
  });
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.message || "Failed to update favorites.");
  }

  return data;
}

export async function fetchUserFavoritesApi() {
  const data = await favoriteRequest("GET");
  if (!Array.isArray(data.favorites)) {
    throw new Error("The favorites API returned an unexpected response.");
  }
  return data.favorites;
}

export function addUserFavoriteApi(isbn) {
  return favoriteRequest("PUT", isbn);
}

export function deleteUserFavoriteApi(isbn) {
  return favoriteRequest("DELETE", isbn);
}

export async function deleteReviewApi(reviewId) {
  const response = await fetch(`${API_BASE_URL}/reviews/${reviewId}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error("Failed to delete review.");
  }
  return response.json();
}

export async function updateReviewApi(reviewId, score, text) {
  const response = await fetch(`${API_BASE_URL}/reviews/${reviewId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ score, text }),
  });
  if (!response.ok) {
    throw new Error("Failed to update review.");
  }
  return response.json();
}

export async function adminAddBookApi(bookData, userId) {
  const res = await fetch("/api/admin/books", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...bookData, user_id: userId }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.error || "Failed to add book");
  }
  return res.json();
}

export async function adminUpdateBookApi(isbn, bookData, userId) {
  const res = await fetch(`/api/admin/books/${isbn}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...bookData, user_id: userId }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.error || "Failed to update book");
  }
  return res.json();
}

export async function adminDeleteBookApi(isbn, userId) {
  const res = await fetch(`/api/admin/books/${isbn}?user_id=${userId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.error || "Failed to delete book");
  }
  return res.json();
}

export async function adminUploadImageApi(file, userId) {
  const formData = new FormData();
  formData.append("image", file);
  formData.append("user_id", userId);

  const res = await fetch("/api/admin/upload-image", {
    method: "POST",
    body: formData, // Note: Do not set Content-Type header manually when using FormData
  });

  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.error || "Failed to upload image");
  }
  return res.json();
}