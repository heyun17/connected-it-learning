const scopeButtons = document.querySelectorAll(".scope-option[data-scope]");
const scopeStatus = document.querySelector("#scope-status");

scopeButtons.forEach((button) => {
    button.addEventListener("click", async () => {
        const learningScope = Number(button.dataset.scope);
        scopeButtons.forEach((item) => {
            item.disabled = true;
        });
        scopeStatus.textContent = "";

        try {
            const response = await fetch("/api/settings", {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    learning_scope: learningScope,
                    daily_new_limit: 20,
                }),
            });
            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                throw new Error(data.detail || "학습 범위를 저장하지 못했습니다.");
            }
            window.location.href = "/home";
        } catch (error) {
            scopeStatus.textContent = error.message;
            scopeButtons.forEach((item) => {
                item.disabled = false;
            });
        }
    });
});
