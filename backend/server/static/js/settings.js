const settingsForm = document.querySelector("#settings-form");
const settingsStatus = document.querySelector("#settings-status");
const dailyNewLimitInput = document.querySelector("#daily-new-limit");

settingsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    settingsStatus.textContent = "";

    const selectedScope = settingsForm.querySelector('input[name="learning_scope"]:checked');
    const learningScope = Number(selectedScope?.value);
    const dailyNewLimit = Number(dailyNewLimitInput.value);

    if (![1, 2, 3].includes(learningScope)) {
        settingsStatus.textContent = "학습 범위를 선택해 주세요.";
        return;
    }
    if (!Number.isInteger(dailyNewLimit) || dailyNewLimit < 1) {
        settingsStatus.textContent = "하루 신규 학습량은 1 이상의 정수로 입력해 주세요.";
        return;
    }

    const submitButton = settingsForm.querySelector('button[type="submit"]');
    submitButton.disabled = true;

    try {
        const response = await fetch("/api/settings", {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                learning_scope: learningScope,
                daily_new_limit: dailyNewLimit,
            }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(data.detail || "설정을 저장하지 못했습니다.");
        }
        window.location.replace("/home");
    } catch (error) {
        settingsStatus.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});
