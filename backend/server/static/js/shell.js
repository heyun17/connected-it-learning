const logoutButton = document.querySelector("#logout-button");
const logoutModal = document.querySelector("#logout-modal");
const logoutCancel = document.querySelector("#logout-cancel");
const logoutConfirm = document.querySelector("#logout-confirm");
const shellStatus = document.querySelector("#shell-status");

function openLogoutModal() {
    logoutModal.hidden = false;
    logoutConfirm.focus();
}

function closeLogoutModal() {
    logoutModal.hidden = true;
}

async function logout() {
    logoutConfirm.disabled = true;

    try {
        const response = await fetch("/api/session/logout", {method: "POST"});
        if (!response.ok) {
            const data = await response.json().catch(() => ({}));
            throw new Error(data.detail || "로그아웃하지 못했습니다.");
        }
        window.location.href = "/";
    } catch (error) {
        shellStatus.textContent = error.message;
        closeLogoutModal();
        logoutConfirm.disabled = false;
    }
}

logoutButton.addEventListener("click", openLogoutModal);
logoutCancel.addEventListener("click", closeLogoutModal);
logoutConfirm.addEventListener("click", logout);

logoutModal.addEventListener("click", (event) => {
    if (event.target === logoutModal) {
        closeLogoutModal();
    }
});

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !logoutModal.hidden) {
        closeLogoutModal();
    }
});
