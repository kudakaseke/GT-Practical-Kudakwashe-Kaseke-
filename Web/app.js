const sessionKey = "wiremit-demo-customer";
const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const statusLabels = { PENDING: "Pending", PAID: "Paid", FAILED: "Failed", CANCELLED: "Cancelled" };

async function request(path, options) {
    const response = await fetch(path, options);
    // Read the response body so the page can display the API's validation message.
    const data = await response.json();
    if (!response.ok) {
        const error = new Error(data.error || `Request failed (${response.status}).`);
        error.status = response.status;
        throw error;
    }
    return data;
}

function showMessage(element, message = "") {
    element.textContent = message;
    element.hidden = !message;
}

function setupSignIn(customers) {
    const form = document.querySelector("#sign-in-form");
    const nameInput = document.querySelector("#sign-in-name");
    const signInButton = document.querySelector("#sign-in-button");
    const error = document.querySelector("#sign-in-error");
    if (!customers.length) {
        showMessage(error, "No demo customers are available.");
        return;
    }

    const names = new Intl.ListFormat("en", { type: "disjunction" }).format(customers.map(({ name }) => name));
    showMessage(document.querySelector("#demo-names"), `Try ${names}.`);
    signInButton.disabled = false;

    nameInput.addEventListener("input", () => {
        nameInput.removeAttribute("aria-invalid");
        showMessage(error);
    });
    form.addEventListener("submit", event => {
        event.preventDefault();
        // Ignore differences in case and extra spaces when matching a demo name.
        const enteredName = nameInput.value.trim().replace(/\s+/g, " ").toLowerCase();
        const customer = customers.find(({ name }) => name.toLowerCase() === enteredName);
        if (!customer) {
            showMessage(error, "Enter one of the demo names shown above.");
            nameInput.setAttribute("aria-invalid", "true");
            nameInput.focus();
            return;
        }

        // Keep the demo customer ID as the user moves between pages in this tab.
        sessionStorage.setItem(sessionKey, String(customer.id));
        signInButton.disabled = true;
        window.location.replace("./home.html");
    });
}

function signOut() {
    sessionStorage.removeItem(sessionKey);
    window.location.replace("./signin.html");
}

async function setupSendMoney(customer) {
    const recipient = document.querySelector("#recipient");
    const amount = document.querySelector("#amount");
    const fee = document.querySelector("#fee");
    const total = document.querySelector("#total");
    const form = document.querySelector("#transfer-form");
    const submitButton = document.querySelector("#submit-transfer");
    const formError = document.querySelector("#form-error");
    const formSuccess = document.querySelector("#form-success");
    const viewHistory = document.querySelector("#view-history");
    let quoteVersion = 0;
    let submitting = false;

    function updateSubmitButton() {
        submitButton.disabled = submitting || !recipient.value;
        submitButton.textContent = submitting ? "Creating…" : "Create transfer";
    }

    async function updateQuote() {
        // Ignore responses for earlier keystrokes so the quote matches the current amount.
        const version = ++quoteVersion;
        fee.textContent = "—";
        total.textContent = "—";
        const value = amount.value.trim();
        if (!value) return;

        try {
            const quote = await request(`/quote?amount=${encodeURIComponent(value)}`);
            if (version === quoteVersion) {
                fee.textContent = currency.format(quote.fee);
                total.textContent = currency.format(quote.total);
            }
        } catch {
            // Leave the quote blank while the amount is incomplete. Submit shows validation errors.
        }
    }

    async function createTransfer(event) {
        event.preventDefault();
        if (submitButton.disabled) return;

        submitting = true;
        updateSubmitButton();
        showMessage(formError);
        showMessage(formSuccess);
        viewHistory.hidden = true;
        try {
            // Send the amount as text so the API can check its decimal precision.
            const transfer = await request("/transfers", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    customerId: customer.id,
                    recipientId: Number(recipient.value),
                    amount: amount.value.trim(),
                }),
            });
            showMessage(formSuccess, `Transfer #${transfer.id} created for ${currency.format(transfer.total)} total.`);
            viewHistory.hidden = false;
            amount.value = "";
            updateQuote();
        } catch (error) {
            showMessage(formError, error.message);
        } finally {
            submitting = false;
            updateSubmitButton();
        }
    }

    recipient.addEventListener("change", updateSubmitButton);
    amount.addEventListener("input", () => {
        showMessage(formError);
        showMessage(formSuccess);
        viewHistory.hidden = true;
        updateQuote();
    });
    form.addEventListener("submit", createTransfer);

    try {
        const recipients = await request(`/customers/${customer.id}/recipients`);
        for (const { id, name } of recipients) {
            recipient.add(new Option(name, id));
        }
        recipient.disabled = recipients.length === 0;
        if (recipient.disabled) showMessage(formError, "This customer has no saved recipients.");
    } catch (error) {
        showMessage(formError, error.message);
    }
    updateSubmitButton();
    updateQuote();
}

function textCell(heading, detail) {
    const cell = document.createElement("td");
    const label = document.createElement("strong");
    const caption = document.createElement("small");
    // textContent keeps names and values from being interpreted as HTML.
    label.textContent = heading;
    caption.textContent = detail;
    cell.append(label, caption);
    return cell;
}

function setupTransactions(customer) {
    const statusFilter = document.querySelector("#status-filter");
    const historyMessage = document.querySelector("#history-message");
    const historyError = document.querySelector("#history-error");
    const historySuccess = document.querySelector("#history-success");
    const table = document.querySelector("#table-scroll");
    const transferRows = document.querySelector("#transfer-rows");
    let historyVersion = 0;

    // Keep the history usable if only the recipient name lookup fails.
    const recipientNames = request(`/customers/${customer.id}/recipients`)
        .then(recipients => new Map(recipients.map(({ id, name }) => [id, name])))
        .catch(() => new Map());

    function createRow(transfer, names) {
        const row = document.createElement("tr");
        const name = names.get(transfer.recipientId) || `Recipient #${transfer.recipientId}`;
        const timestamp = dateFormat.format(new Date(transfer.createdAt));
        const nameCell = textCell(name, `#${transfer.id} · ${timestamp}`);
        const amountCell = textCell(currency.format(transfer.amount), `Total ${currency.format(transfer.total)}`);
        amountCell.className = "amount-cell";

        const statusCell = document.createElement("td");
        const status = document.createElement("span");
        status.className = `status status-${transfer.status.toLowerCase()}`;
        status.textContent = statusLabels[transfer.status];
        statusCell.append(status);

        const actionCell = document.createElement("td");
        if (transfer.status === "PENDING") {
            const actions = document.createElement("div");
            actions.className = "transfer-actions";
            for (const [action, label] of [["approve", "Approve"], ["cancel", "Cancel"]]) {
                const button = document.createElement("button");
                button.type = "button";
                button.className = `${action}-button`;
                button.textContent = label;
                button.setAttribute("aria-label", `${label} transfer #${transfer.id} to ${name}`);
                button.addEventListener("click", () => changeTransferStatus(transfer.id, action, actions));
                actions.append(button);
            }
            actionCell.append(actions);
        }
        row.append(nameCell, amountCell, statusCell, actionCell);
        return row;
    }

    async function loadTransfers() {
        // Keep older responses from replacing the results for the latest filter.
        const version = ++historyVersion;
        const filter = statusFilter.value;
        const query = filter ? `?status=${encodeURIComponent(filter)}` : "";
        table.hidden = true;
        showMessage(historyMessage, "Loading transfers…");

        try {
            const [rows, names] = await Promise.all([
                request(`/customers/${customer.id}/transfers${query}`),
                recipientNames,
            ]);
            if (version !== historyVersion) return;
            transferRows.replaceChildren(...rows.map(transfer => createRow(transfer, names)));
            table.hidden = rows.length === 0;
            showMessage(historyMessage, rows.length ? "" : "No transfers match this view.");
        } catch (error) {
            if (version === historyVersion) showMessage(historyMessage, error.message);
        }
    }

    async function changeTransferStatus(id, action, actions) {
        const buttons = actions.querySelectorAll("button");
        buttons.forEach(button => { button.disabled = true; });
        showMessage(historyError);
        showMessage(historySuccess);
        try {
            const transfer = await request(`/transfers/${id}/${action}`, { method: "PATCH" });
            const outcome = transfer.status === "PAID" ? "approved and marked as paid" : "cancelled";
            showMessage(historySuccess, `Transfer #${id} ${outcome}.`);
            await loadTransfers();
        } catch (error) {
            showMessage(historyError, error.message);
            if (error.status === 404 || error.status === 409) {
                await loadTransfers();
            } else {
                buttons.forEach(button => { button.disabled = false; });
            }
        }
    }

    statusFilter.addEventListener("change", loadTransfers);
    loadTransfers();
}

async function start() {
    // All pages share this script. The body's data-page attribute selects the setup to run.
    const page = document.body.dataset.page;
    const signInPage = page === "signin";
    const pageError = document.querySelector(signInPage ? "#sign-in-error" : "#page-error");
    try {
        const savedId = sessionStorage.getItem(sessionKey);
        if (!signInPage && !savedId) {
            window.location.replace("./signin.html");
            return;
        }

        const customers = await request("/customers");
        const customer = customers.find(({ id }) => String(id) === savedId);
        if (signInPage) {
            if (customer) {
                // Preserve bookmarks from the former dashboard's section links.
                const oldPage = { "#send-money": "./sendmoney.html", "#transaction-history": "./transactionhistory.html" };
                window.location.replace(oldPage[window.location.hash] || "./home.html");
            } else {
                setupSignIn(customers);
            }
            return;
        }
        if (!customer) {
            signOut();
            return;
        }

        const signOutButton = document.querySelector("#sign-out");
        signOutButton.addEventListener("click", signOut);
        signOutButton.hidden = false;
        document.querySelector("#main-nav").hidden = false;
        document.querySelector("#page-content").hidden = false;

        if (page === "home") document.querySelector("#home-title").textContent = `Welcome, ${customer.name}`;
        if (page === "sendmoney") await setupSendMoney(customer);
        if (page === "transaction") setupTransactions(customer);
    } catch (error) {
        showMessage(pageError, error.message);
    }
}

// Refresh restored pages so they check the current session and transfer data again.
window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
});
start();
