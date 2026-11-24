/* Global API client: JSON, session cookies and CSRF headers. */
(function () {
  "use strict";

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function messageFrom(payload, status) {
    if (payload && payload.error && payload.error.message) {
      return payload.error.message;
    }
    return "Request failed (" + status + ").";
  }

  async function request(path, options) {
    var opts = options || {};
    var method = (opts.method || "GET").toUpperCase();
    var headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    var body = opts.body;

    if (body && typeof body !== "string" && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    if (method !== "GET" && method !== "HEAD") {
      var token = csrfToken();
      if (token) {
        headers["X-CSRFToken"] = token;
      }
    }

    var response = await fetch(path, {
      method: method,
      headers: headers,
      body: body,
      credentials: "same-origin"
    });

    var text = await response.text();
    var payload = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch (err) {
        payload = null;
      }
    }

    if (!response.ok || (payload && payload.success === false)) {
      var error = new Error(messageFrom(payload, response.status));
      error.status = response.status;
      error.payload = payload;
      if (response.status === 401 && window.location.pathname !== "/login") {
        window.location.assign("/login");
      }
      throw error;
    }

    return payload ? payload.data : null;
  }

  window.Api = {
    request: request,
    get: function (path) {
      return request(path, { method: "GET" });
    },
    post: function (path, body) {
      return request(path, { method: "POST", body: body });
    },
    patch: function (path, body) {
      return request(path, { method: "PATCH", body: body });
    },
    del: function (path) {
      return request(path, { method: "DELETE" });
    }
  };
})();
