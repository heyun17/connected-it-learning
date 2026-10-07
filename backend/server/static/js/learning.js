const state = {
    current: null,
    revealed: false,
    busy: false,
    audioGeneration: 0,
};

const elements = {
    card: document.querySelector("#learning-card"),
    completionCard: document.querySelector("#completion-card"),
    category: document.querySelector("#category-badge"),
    tags: document.querySelector("#tag-list"),
    stageLabel: document.querySelector("#stage-label"),
    termName: document.querySelector("#term-name"),
    termAudioControls: document.querySelector("#term-audio-controls"),
    fullNameFront: document.querySelector("#full-name-front"),
    fullNameAudioControls: document.querySelector("#full-name-audio-controls"),
    revealButton: document.querySelector("#reveal-button"),
    answerArea: document.querySelector("#answer-area"),
    stageContent: document.querySelector("#stage-content"),
    ratingButtons: [...document.querySelectorAll(".rating-button")],
    status: document.querySelector("#status-message"),
    phaseLabel: document.querySelector("#phase-label"),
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

function playAudioOnce(url) {
    if (!url) return Promise.resolve(false);

    return new Promise((resolve) => {
        const audio = new Audio(url);
        let settled = false;
        const finish = (played) => {
            if (settled) return;
            settled = true;
            resolve(played);
        };

        audio.addEventListener("ended", () => finish(true), {once: true});
        audio.addEventListener("error", () => finish(false), {once: true});

        const result = audio.play();
        if (result && typeof result.catch === "function") {
            result.catch(() => finish(false));
        }
    });
}

function renderAudioButton(container, label, url) {
    container.replaceChildren();
    if (!url) return;

    const button = document.createElement("button");
    button.type = "button";
    button.className = "audio-button";
    button.textContent = label;
    button.addEventListener("click", async () => {
        const played = await playAudioOnce(url);
        if (!played) {
            elements.status.textContent = "오디오를 재생하지 못했습니다.";
        }
    });
    container.append(button);
}

function renderAudioControls(term, stage) {
    const showTermAudio = stage === 1 || stage === 2;
    renderAudioButton(
        elements.termAudioControls,
        "용어 발음 듣기",
        showTermAudio ? term.pronunciation_audio : null,
    );

    renderAudioButton(
        elements.fullNameAudioControls,
        "풀네임 발음 듣기",
        term.full_name_pronunciation_audio,
    );
}

async function autoPlayStageAudio(term, stage, generation) {
    const sequence = [];

    if (stage === 1) {
        if (term.pronunciation_audio) sequence.push(term.pronunciation_audio);
        if (term.full_name_pronunciation_audio) {
            sequence.push(term.full_name_pronunciation_audio);
            sequence.push(term.full_name_pronunciation_audio);
        }
    } else if (stage === 2 && term.full_name_pronunciation_audio) {
        sequence.push(term.full_name_pronunciation_audio);
    }

    for (const url of sequence) {
        if (generation !== state.audioGeneration) return;
        const played = await playAudioOnce(url);
        if (!played) return;
    }
}

function renderCard(data) {
    state.audioGeneration += 1;
    const audioGeneration = state.audioGeneration;
    state.current = data;
    state.revealed = false;

    if (data.complete) {
        elements.card.hidden = true;
        elements.completionCard.hidden = false;
        elements.phaseLabel.textContent = "학습 완료";
        elements.progressLabel.textContent = "";
        elements.completedCount.textContent = String(data.completed_count);
        elements.againCount.textContent = String(data.again_count);
        elements.completionTitle.textContent = data.message || "오늘의 학습을 완료했습니다.";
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
    renderAudioControls(term, stage);

    elements.stageContent.innerHTML = stageContent(term, stage);
    elements.answerArea.hidden = true;
    elements.revealButton.hidden = false;
    elements.status.textContent = data.message || "";

    if (data.phase === "new") {
        elements.phaseLabel.textContent = "신규 학습";
        elements.progressLabel.textContent = `${data.new_position} / ${data.new_total}`;
    } else {
        elements.phaseLabel.textContent = "복습";
        elements.progressLabel.textContent = "FSRS due";
    }

    autoPlayStageAudio(term, stage, audioGeneration);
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
    state.audioGeneration += 1;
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
