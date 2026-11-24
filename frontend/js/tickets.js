/* Ticket creation and comment forms. */
(function () {
  "use strict";

  function clearFieldErrors(form) {
    form.querySelectorAll("[data-error-for]").forEach(function (element) {
      element.hidden = true;
      element.textContent = "";
    });
  }

  function showFieldErrors(form, fields) {
    Object.keys(fields || {}).forEach(function (name) {
      var element = form.querySelector('[data-error-for="' + name + '"]');
      if (element) {
        element.textContent = fields[name];
        element.hidden = false;
      }
    });
  }

  function showFormError(box, message) {
    if (!box) {
      return;
    }
    box.textContent = message;
    box.hidden = false;
  }

  function hideFormError(box) {
    if (!box) {
      return;
    }
    box.hidden = true;
    box.textContent = "";
  }

  function value(id) {
    var element = document.getElementById(id);
    return element ? element.value : "";
  }

  /* ---------------------------------------------------------- new ticket */
  var ticketForm = document.getElementById("ticket-form");
  if (ticketForm) {
    var ticketError = document.getElementById("form-error");
    var ticketSubmit = document.getElementById("ticket-submit");

    ticketForm.addEventListener("input", function (event) {
      hideFormError(ticketError);
      var field = event.target.getAttribute("name");
      if (field) {
        var error = ticketForm.querySelector('[data-error-for="' + field + '"]');
        if (error) {
          error.hidden = true;
          error.textContent = "";
        }
      }
    });

    ticketForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      hideFormError(ticketError);
      clearFieldErrors(ticketForm);

      var payload = {
        short_description: value("short_description").trim(),
        detailed_description: value("detailed_description").trim(),
        additional_info: value("additional_info").trim(),
        category: value("category"),
        priority: value("priority")
      };

      if (!payload.short_description || !payload.detailed_description) {
        showFormError(ticketError, "Add a summary and a description before submitting.");
        return;
      }

      var originalLabel = ticketSubmit.textContent;
      ticketSubmit.disabled = true;
      ticketSubmit.textContent = "Submitting…";

      try {
        var data = await Api.post("/api/v1/tickets", payload);
        window.location.assign((data && data.redirect) || "/employee/tickets");
      } catch (error) {
        showFormError(ticketError, error.message || "The ticket could not be submitted.");
        if (error.payload && error.payload.error && error.payload.error.fields) {
          showFieldErrors(ticketForm, error.payload.error.fields);
        }
        ticketSubmit.disabled = false;
        ticketSubmit.textContent = originalLabel;
      }
    });
  }

  /* ------------------------------------------------------------- comments */
  var commentForm = document.getElementById("comment-form");
  if (commentForm) {
    var commentError = document.getElementById("comment-error");
    var commentSubmit = document.getElementById("comment-submit");
    var ticketNumber = commentForm.getAttribute("data-ticket-number");

    commentForm.addEventListener("input", function () {
      hideFormError(commentError);
    });

    commentForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      hideFormError(commentError);
      clearFieldErrors(commentForm);

      var body = value("comment-body").trim();
      if (!body) {
        showFormError(commentError, "Write a comment before posting.");
        return;
      }

      var internalBox = document.getElementById("is-internal");
      var originalLabel = commentSubmit.textContent;
      commentSubmit.disabled = true;
      commentSubmit.textContent = "Posting…";

      try {
        await Api.post(
          "/api/v1/tickets/" + encodeURIComponent(ticketNumber) + "/comments",
          {
            body: body,
            is_internal: Boolean(internalBox && internalBox.checked)
          }
        );
        window.location.hash = "conversation";
        window.location.reload();
      } catch (error) {
        showFormError(commentError, error.message || "The comment could not be posted.");
        if (error.payload && error.payload.error && error.payload.error.fields) {
          showFieldErrors(commentForm, error.payload.error.fields);
        }
        commentSubmit.disabled = false;
        commentSubmit.textContent = originalLabel;
      }
    });
  }
})();
