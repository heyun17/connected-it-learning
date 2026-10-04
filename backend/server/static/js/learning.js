const state = {
    current: null,
    revealed: false,
    busy: false,
};

const elements = {
    card: document.querySelector("#learning-card"),
    completionCard: document.querySelector("#completion-card"),
    category: document.querySelector("#category-badge"),
    tags: document.querySelector("#tag-list"),
    stageLabel: document.querySelector("#stage-label"),
    termName: document.querySelector("#term-name"),
    fullNameFront: document.querySelector("#full-name-front"),
    revealButton: document.querySelector("#reveal-button"),
    answerArea: document.querySelector("#answer-area"),
    stageContent: document.querySelector("#stage-content"),
    ratingButtons: [...document.querySelectorAll(".rating-button")],
    status: document.querySelector("#status-message"),
    lapLabel: document.querySelector("#lap-label"),
    progressLabel: document.querySelector("#progress-label"),
    completedCount: document.querySelector("#completed-count"),
    againCount: document.querySelector("#again-count"),
    completionTitle: document.querySelector("#completion-title"),
    logoutButton: document.querySelector("#logout-button"),
    logoutModal: document.querySelector("#logout-modal"),
    logoutCancel: document.querySelector("#logout-cancel"),
    logoutConfirm: document.querySelector("#logout-confirm"),
};

const stageNames = {
    1: "1단계 · 이름과 정체 파악",
    2: "2단계 · IT 개념과 맥락 이해",
    3: "3단계 · 핵심 내용과 실제 사용 이해",
};

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function infoBlock(title, value) {
    if (!value) return "";
    return `
        <section class="info-block">
            <h3 class="info-title">${escapeHtml(title)}</h3>
            <p class="info-value">${escapeHtml(value)}</p>
        </section>
    `;
}

function listBlock(title, values) {
    if (!Array.isArray(values) || values.length === 0) return "";
    return `
        <section class="info-block">
            <h3 class="info-title">${escapeHtml(title)}</h3>
            <ul class="info-list">
                ${values.map((value) => `<li>${escapeHtml(value)}</li>`).join("")}
            </ul>
        </section>
    `;
}

function stageContent(term, stage) {
    if (stage === 1) {
        return [
            infoBlock("풀네임", term.full_name),
            infoBlock("사전적 의미", term.dictionary_meaning),
        ].join("");
    }

    if (stage === 2) {
        return [
            infoBlock("풀네임", term.full_name),
            infoBlock("사전적 의미", term.dictionary_meaning),
            infoBlock("IT에서의 정의", term.it_definition),
            listBlock("자주 사용하는 곳", term.common_usage),
        ].join("");
    }

    return [
        term.full_name
            ? '<p class="stage3-full-name-note">3단계에서는 풀네임 텍스트를 기본 화면에서 숨깁니다.</p>'
            : "",
        infoBlock("IT에서의 정의", term.it_definition),
        infoBlock("핵심 내용", term.core_content),
        listBlock("자주 사용하는 곳", term.common_usage),
        listBlock("사용 예시", term.usage_example),
    ].join("");
}

function renderCard(data) {
    state.current = data;
    state.revealed = false;

    if (data.complete) {
        elements.card.hidden = true;
        elements.completionCard.hidden = false;
        elements.lapLabel.textContent = "학습 완료";
        elements.progressLabel.textContent = "";
        elements.completedCount.textContent = String(data.completed_count);
        elements.againCount.textContent = String(data.again_count);
        elements.completionTitle.textContent = "오늘의 학습을 완료했습니다.";
        return;
    }

    elements.card.hidden = false;
    elements.completionCard.hidden = true;

    const term = data.term;
    const stage = data.learning_stage || 1;

    elements.category.textContent = term.category.name;
    elements.tags.innerHTML = term.tags
        .map((tag) => `<span class="tag">${escapeHtml(tag.name)}</span>`)
        .join("");

    elements.stageLabel.textContent = stageNames[stage];
    elements.termName.textContent = term.term;

    const showFullNameOnFront = stage !== 3 && Boolean(term.full_name);
    elements.fullNameFront.textContent = showFullNameOnFront ? term.full_name : "";

    elements.stageContent.innerHTML = stageContent(term, stage);
    elements.answerArea.hidden = true;
    elements.revealButton.hidden = false;
    elements.status.textContent = data.message || "";

    const lapText = data.lap_number === 1
        ? "첫 바퀴"
        : `재출제 ${data.lap_number - 1}바퀴`;
    elements.lapLabel.textContent = lapText;
    elements.progressLabel.textContent = `${data.lap_position} / ${data.lap_size}`;
}

async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));

    if (response.status === 401) {
        window.location.href = "/";
        throw new Error("사용자 세션이 종료되었습니다.");
    }

    if (!response.ok) {
        throw new Error(data.detail || `요청 실패: ${response.status}`);
    }

    return data;
}

async function loadCurrentCard() {
    elements.status.textContent = "";

    try {
        const data = await fetchJson("/api/learning/current");
        renderCard(data);
    } catch (error) {
        elements.status.textContent = error.message;
    }
}

async function rateCard(rating) {
    if (state.busy || !state.current || state.current.complete) return;

    state.busy = true;
    elements.ratingButtons.forEach((button) => {
        button.disabled = true;
    });
    elements.status.textContent = "저장 중...";

    try {
        const data = await fetchJson("/api/learning/rate", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({rating}),
        });
        renderCard(data);
    } catch (error) {
        elements.status.textContent = error.message;
    } finally {
        state.busy = false;
        elements.ratingButtons.forEach((button) => {
            button.disabled = false;
        });
    }
}

function openLogoutModal() {
    elements.logoutModal.hidden = false;
    elements.logoutConfirm.focus();
}

function closeLogoutModal() {
    elements.logoutModal.hidden = true;
}

async function logout() {
    elements.logoutConfirm.disabled = true;

    try {
        await fetchJson("/api/session/logout", {method: "POST"});
        window.location.href = "/";
    } catch (error) {
        elements.status.textContent = error.message;
        closeLogoutModal();
        elements.logoutConfirm.disabled = false;
    }
}

elements.revealButton.addEventListener("click", () => {
    state.revealed = true;
    elements.answerArea.hidden = false;
    elements.revealButton.hidden = true;
});

elements.ratingButtons.forEach((button) => {
    button.addEventListener("click", () => {
        rateCard(Number(button.dataset.rating));
    });
});

elements.logoutButton.addEventListener("click", openLogoutModal);
elements.logoutCancel.addEventListener("click", closeLogoutModal);
elements.logoutConfirm.addEventListener("click", logout);

elements.logoutModal.addEventListener("click", (event) => {
    if (event.target === elements.logoutModal) {
        closeLogoutModal();
    }
});

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !elements.logoutModal.hidden) {
        closeLogoutModal();
    }
});

loadCurrentCard();
