const form = document.querySelector("#login-form");
const usernameInput = document.querySelector("#username");
const status = document.querySelector("#login-status");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const username = usernameInput.value.trim();
    status.textContent = "";

    if (!username) {
        status.textContent = "사용자 이름을 입력해 주세요.";
        usernameInput.focus();
        return;
    }

    const submitButton = form.querySelector("button[type='submit']");
    submitButton.disabled = true;

    try {
        const response = await fetch("/api/session/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({username}),
        });

        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.detail || "사용자 정보를 불러오지 못했습니다.");
        }

        window.location.href = "/home";
    } catch (error) {
        status.textContent = error.message;
        submitButton.disabled = false;
    }
});
