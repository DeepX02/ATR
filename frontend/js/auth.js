/* Login form, password reveal and sign-out handling. */
(function () {
  "use strict";

  var form = document.getElementById("login-form");

  if (form) {
    var errorBox = document.getElementById("login-error");
    var submit = document.getElementById("login-submit");
    var email = document.getElementById("email");
    var password = document.getElementById("password");
    var toggle = document.querySelector("[data-toggle-password]");

    function showError(message) {
      errorBox.textContent = message;
      errorBox.hidden = false;
    }

    function clearError() {
      errorBox.hidden = true;
      errorBox.textContent = "";
    }

    [email, password].forEach(function (input) {
      if (input) {
        input.addEventListener("input", clearError);
      }
    });

    if (toggle && password) {
      toggle.addEventListener("click", function () {
        var revealing = password.type === "password";
        password.type = revealing ? "text" : "password";
        toggle.textContent = revealing ? "Hide" : "Show";
        toggle.setAttribute("aria-pressed", String(revealing));
      });
    }

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      clearError();

      var emailValue = email.value.trim();
      var passwordValue = password.value;

      if (!emailValue || !passwordValue) {
        showError("Enter your email address and password.");
        return;
      }

      var originalLabel = submit.textContent;
      submit.disabled = true;
      submit.textContent = "Signing in…";

      try {
        var data = await Api.post("/api/v1/auth/login", {
          email: emailValue,
          password: passwordValue
        });
        window.location.assign((data && data.redirect) || "/");
      } catch (error) {
        showError(error.message || "Unable to sign in. Please try again.");
        submit.disabled = false;
        submit.textContent = originalLabel;
        password.focus();
        password.select();
      }
    });
  }

  document.querySelectorAll("[data-logout]").forEach(function (button) {
    button.addEventListener("click", async function () {
      button.disabled = true;
      try {
        await Api.post("/api/v1/auth/logout", {});
      } catch (error) {
        /* Redirect regardless: the local session is no longer trusted. */
      }
      window.location.assign("/login");
    });
  });
})();
