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

  /* --------------------------------------- technician / manager actions */
  var ACTION_LABELS = {
    start: "Start work",
    resolve: "Resolve ticket",
    unassign: "Unassign ticket"
  };

  async function postTicketAction(ticketNumber, action) {
    return Api.post(
      "/api/v1/tickets/" + encodeURIComponent(ticketNumber) + "/" + action
    );
  }

  function bindTicketActionButtons(selector, errorBoxId) {
    var errorBox = document.getElementById(errorBoxId);
    document.querySelectorAll(selector).forEach(function (button) {
      button.addEventListener("click", async function () {
        var action = button.getAttribute(
          selector === "[data-tech-action]" ? "data-tech-action" : "data-ticket-action"
        );
        var ticketNumber = button.getAttribute("data-ticket-number");
        if (!action || !ticketNumber) {
          return;
        }
        if (action === "resolve" || action === "unassign") {
          var verb = action === "resolve" ? "resolve" : "unassign";
          if (!window.confirm("Are you sure you want to " + verb + " " + ticketNumber + "?")) {
            return;
          }
        }
        hideFormError(errorBox);
        button.disabled = true;
        var originalLabel = button.textContent;
        button.textContent = "Working…";
        try {
          await postTicketAction(ticketNumber, action);
          window.location.reload();
        } catch (error) {
          showFormError(
            errorBox,
            error.message || "The action could not be completed."
          );
          button.disabled = false;
          button.textContent = originalLabel;
        }
      });
    });
  }

  bindTicketActionButtons("[data-tech-action]", "tech-action-error");
  bindTicketActionButtons("[data-ticket-action]", "ticket-action-error");

  /* ------------------------------------------------ manager manual assign */
  var manualAssignForm = document.getElementById("manual-assign-form");
  if (manualAssignForm) {
    var manualAssignError = document.getElementById("manual-assign-error");
    var manualAssignSubmit = document.getElementById("manual-assign-submit");
    var manualAssignTicket = manualAssignForm.getAttribute("data-ticket-number");
    var departmentSelect = document.getElementById("department-id");
    var technicianSelect = document.getElementById("technician-id");

    // Snapshot every technician option so the list can be filtered by department.
    var allTechnicianOptions = technicianSelect
      ? Array.prototype.slice.call(
          technicianSelect.querySelectorAll("option[data-team-id]")
        )
      : [];
    var preselectedTechnicianId = "";
    allTechnicianOptions.forEach(function (option) {
      if (option.selected) {
        preselectedTechnicianId = option.value;
      }
    });

    function fillTechnicians(preserveSelection) {
      var departmentId = departmentSelect ? departmentSelect.value : "";
      technicianSelect.innerHTML = "";

      var placeholder = document.createElement("option");
      placeholder.value = "";
      technicianSelect.appendChild(placeholder);

      if (!departmentId) {
        placeholder.textContent = "Choose a department first…";
        technicianSelect.disabled = true;
        return;
      }

      var matches = allTechnicianOptions.filter(function (option) {
        return option.getAttribute("data-team-id") === departmentId;
      });

      if (matches.length === 0) {
        placeholder.textContent = "No technicians in this department";
        technicianSelect.disabled = true;
        return;
      }

      placeholder.textContent = "Choose a technician…";
      matches.forEach(function (option) {
        var clone = option.cloneNode(true);
        clone.selected =
          preserveSelection && option.value === preselectedTechnicianId;
        technicianSelect.appendChild(clone);
      });
      technicianSelect.disabled = false;
    }

    if (departmentSelect && technicianSelect) {
      fillTechnicians(true);
      departmentSelect.addEventListener("change", function () {
        fillTechnicians(false);
      });
    }

    manualAssignForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      hideFormError(manualAssignError);

      var departmentId = departmentSelect ? departmentSelect.value : "";
      var technicianId = technicianSelect ? technicianSelect.value : "";
      if (!departmentId) {
        showFormError(manualAssignError, "Choose a department first.");
        return;
      }
      if (!technicianId) {
        showFormError(manualAssignError, "Choose a technician first.");
        return;
      }

      var originalLabel = manualAssignSubmit.textContent;
      manualAssignSubmit.disabled = true;
      manualAssignSubmit.textContent = "Assigning…";

      try {
        await Api.post(
          "/api/v1/tickets/" +
            encodeURIComponent(manualAssignTicket) +
            "/manual-assign",
          {
            technician_id: Number(technicianId),
            department_id: Number(departmentId)
          }
        );
        window.location.reload();
      } catch (error) {
        showFormError(
          manualAssignError,
          error.message || "The ticket could not be assigned."
        );
        manualAssignSubmit.disabled = false;
        manualAssignSubmit.textContent = originalLabel;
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
