const state = {
    current: null,
    revealed: false,
    busy: false,
    audioGeneration: 0,
    displaySettings: null,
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
    previousCardButton: document.querySelector("#previous-card-button"),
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
    displaySettingsButton: document.querySelector("#display-settings-button"),
    displaySettingsModal: document.querySelector("#display-settings-modal"),
    displaySettingsClose: document.querySelector("#display-settings-close"),
    displaySettingsCancel: document.querySelector("#display-settings-cancel"),
    displaySettingsForm: document.querySelector("#display-settings-form"),
    displaySettingsSave: document.querySelector("#display-settings-save"),
    displaySettingsStatus: document.querySelector("#display-settings-status"),
    fontKey: document.querySelector("#font-key"),
    fontScalePercent: document.querySelector("#font-scale-percent"),
};

const fontLabels = {
    "default": "Noto Sans KR",
    "pretendard": "Pretendard",
    "nanum-square": "나눔스퀘어",
    "nanum-myeongjo": "나눔명조",
    "nanum-barun-gothic": "나눔바른고딕",
    "ridi-batang": "리디바탕",
    "gmarket-sans": "Gmarket Sans",
    "nanum-square-neo": "나눔스퀘어 네오",
    "nanum-square-round": "나눔스퀘어라운드",
    "maru-buri": "마루부리",
    "line-seed-kr": "LINE Seed KR",
    "gangwon-education-modu": "강원교육모두체",
    "gg-century-batang": "경기천년바탕",
};

const displayFieldKeys = [
    "full_name",
    "dictionary_meaning",
    "it_definition",
    "core_content",
    "common_usage",
    "usage_example",
];

const stageNames = {
    1: "1단계 · 이름과 정체 파악",
    2: "2단계 · IT 개념과 맥락 이해",
    3: "3단계 · 핵심 내용과 실제 사용 이해",
};

const domainTagClasses = {
    "Computer Fundamentals": "domain-computer-fundamentals",
    "Linux": "domain-linux",
    "Network": "domain-network",
    "Software Development": "domain-software-development",
    "Web": "domain-web",
    "Data Systems": "domain-data-systems",
    "Security": "domain-security",
    "Cloud": "domain-cloud",
    "Cloud Native": "domain-cloud-native",
    "AI": "domain-ai",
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

function customStageContent(term, visibility) {
    return [
        visibility.full_name ? infoBlock("풀네임", term.full_name) : "",
        visibility.dictionary_meaning ? infoBlock("사전적 의미", term.dictionary_meaning) : "",
        visibility.it_definition ? infoBlock("IT에서의 정의", term.it_definition) : "",
        visibility.core_content ? infoBlock("핵심 내용", term.core_content) : "",
        visibility.common_usage ? listBlock("자주 사용하는 곳", term.common_usage) : "",
        visibility.usage_example ? listBlock("사용 예시", term.usage_example) : "",
    ].join("");
}

function stageContent(term, stage, customVisibility = null) {
    if (customVisibility && stage >= 2) {
        return customStageContent(term, customVisibility);
    }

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
        if (term.pronunciation_audio) {
            sequence.push(term.pronunciation_audio);
            sequence.push(term.pronunciation_audio);
        }
        if (term.full_name_pronunciation_audio) {
            sequence.push(term.full_name_pronunciation_audio);
            sequence.push(term.full_name_pronunciation_audio);
        }
    } else if (stage === 2) {
        if (term.pronunciation_audio) {
            sequence.push(term.pronunciation_audio);
        }
        if (term.full_name_pronunciation_audio) {
            sequence.push(term.full_name_pronunciation_audio);
        }
    }

    for (const url of sequence) {
        if (generation !== state.audioGeneration) return;
        const played = await playAudioOnce(url);
        if (!played) return;
    }
}

function renderCardDisplayPreferences(data) {
    if (!data || data.complete || !data.term) return;

    const term = data.term;
    const stage = data.learning_stage || 1;
    const settings = state.displaySettings;
    const useCustom = Boolean(
        settings?.unlocked
        && settings?.customized
        && stage >= 2
    );
    const visibility = useCustom ? settings.field_visibility : null;

    const showFullNameOnFront = useCustom
        ? Boolean(visibility.full_name && term.full_name)
        : stage !== 3 && Boolean(term.full_name);

    elements.fullNameFront.textContent = showFullNameOnFront ? term.full_name : "";
    elements.stageContent.innerHTML = stageContent(term, stage, visibility);

    const scalePercent = useCustom ? settings.font_scale_percent : 100;
    elements.card.style.setProperty("--font-scale", String(scalePercent / 100));
    elements.card.dataset.fontKey = useCustom ? settings.font_key : "default";
}

function renderCard(data) {
    state.audioGeneration += 1;
    const audioGeneration = state.audioGeneration;
    state.current = data;
    const editing = data.previous_rating != null;
    state.revealed = editing;
    elements.previousCardButton.hidden = !data.previous_review_id;
    elements.previousCardButton.textContent = editing ? "수정 취소" : "이전 카드";
    elements.status.textContent = data.message && !data.complete ? data.message : "";

    const unlockedNow = Boolean(data.display_settings_unlocked);
    elements.displaySettingsButton.hidden = !unlockedNow;
    if (!unlockedNow) state.displaySettings = null;
    if (unlockedNow && !state.displaySettings?.unlocked) {
        loadDisplaySettings();
    }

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
        .map((tag) => {
            const domainClass = tag.tag_kind === "domain"
                ? domainTagClasses[tag.name]
                : null;
            const className = domainClass
                ? `tag domain-tag ${domainClass}`
                : "tag";
            return `<span class="${className}">${escapeHtml(tag.name)}</span>`;
        })
        .join("");

    elements.stageLabel.textContent = stageNames[stage];
    elements.termName.textContent = term.term;

    renderAudioControls(term, stage);
    renderCardDisplayPreferences(data);
    elements.answerArea.hidden = !editing;
    elements.revealButton.hidden = editing;

    if (editing) {
        const label = {1: "다시", 3: "보통", 4: "쉬움"}[data.previous_rating];
        elements.phaseLabel.textContent = "직전 평가 수정";
        elements.progressLabel.textContent = `기존 평가 · ${label}`;
        return;
    }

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
        const error = new Error(data.detail || `요청 실패: ${response.status}`);
        error.status = response.status;
        throw error;
    }

    return data;
}

async function loadDisplaySettings() {
    try {
        const data = await fetchJson("/api/display-settings");
        state.displaySettings = data;
        elements.displaySettingsButton.hidden = !data.unlocked;
        renderCardDisplayPreferences(state.current);
    } catch (error) {
        elements.displaySettingsButton.hidden = true;
        elements.status.textContent = error.message;
    }
}

function fillDisplaySettingsForm() {
    const visibility = state.displaySettings?.field_visibility || {};
    displayFieldKeys.forEach((key) => {
        const input = elements.displaySettingsForm.elements.namedItem(key);
        if (input) {
            input.checked = Boolean(visibility[key]);
        }
    });
    const availableFonts = state.displaySettings?.available_fonts || ["default"];
    elements.fontKey.replaceChildren(
        ...availableFonts.map((key) => {
            const option = document.createElement("option");
            option.value = key;
            option.textContent = fontLabels[key] || key;
            return option;
        }),
    );
    elements.fontKey.value = state.displaySettings?.font_key || "default";
    elements.fontScalePercent.value = String(
        state.displaySettings?.font_scale_percent ?? 100,
    );
}

function openDisplaySettingsModal() {
    if (!state.displaySettings?.unlocked) return;
    fillDisplaySettingsForm();
    elements.displaySettingsStatus.textContent = "";
    elements.displaySettingsModal.hidden = false;
    elements.displaySettingsClose.focus();
}

function closeDisplaySettingsModal() {
    elements.displaySettingsModal.hidden = true;
}

async function saveDisplaySettings(event) {
    event.preventDefault();
    elements.displaySettingsSave.disabled = true;
    elements.displaySettingsStatus.textContent = "저장 중...";

    const fieldVisibility = Object.fromEntries(
        displayFieldKeys.map((key) => {
            const input = elements.displaySettingsForm.elements.namedItem(key);
            return [key, Boolean(input?.checked)];
        }),
    );
    const fontKey = elements.fontKey.value;
    const fontScalePercent = Number(elements.fontScalePercent.value);

    try {
        const data = await fetchJson("/api/display-settings", {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                field_visibility: fieldVisibility,
                font_key: fontKey,
                font_scale_percent: fontScalePercent,
            }),
        });
        state.displaySettings = data;
        renderCardDisplayPreferences(state.current);
        elements.status.textContent = "화면 설정을 저장했습니다.";
        closeDisplaySettingsModal();
    } catch (error) {
        elements.displaySettingsStatus.textContent = error.message;
    } finally {
        elements.displaySettingsSave.disabled = false;
    }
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

function setRatingBusy(busy) {
    state.busy = busy;
    elements.previousCardButton.disabled = busy;
    elements.ratingButtons.forEach((button) => {
        button.disabled = busy;
    });
}

async function handleRatingError(error) {
    if (error.status === 409) await loadCurrentCard();
    elements.status.textContent = error.message;
}

async function showPreviousCard() {
    if (state.busy || !state.current?.previous_review_id) return;

    setRatingBusy(true);
    state.audioGeneration += 1;
    try {
        if (state.current.previous_rating != null) {
            await loadCurrentCard();
        } else {
            const data = await fetchJson(`/api/learning/rating/${state.current.previous_review_id}`);
            renderCard(data);
        }
    } catch (error) {
        await handleRatingError(error);
    } finally {
        setRatingBusy(false);
        if (state.current?.previous_rating != null) elements.ratingButtons[0].focus();
    }
}

async function rateCard(rating) {
    if (state.busy || !state.current || state.current.complete) return;

    setRatingBusy(true);
    state.audioGeneration += 1;
    elements.status.textContent = "저장 중...";

    const card = state.current;
    const editing = card.previous_rating != null;
    const endpoint = editing ? `/api/learning/rating/${card.previous_review_id}` : "/api/learning/rate";
    const body = editing
        ? {rating, revision: card.rating_revision}
        : {
            rating,
            term_id: card.term.term_id,
            expected_review_id: card.latest_review_id,
            expected_rating_revision: card.rating_revision,
        };
    try {
        const data = await fetchJson(endpoint, {
            method: editing ? "PUT" : "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(body),
        });
        if (editing) state.displaySettings = null;
        renderCard(data);
        if (editing) elements.status.textContent = "직전 평가를 수정했습니다.";
    } catch (error) {
        await handleRatingError(error);
    } finally {
        setRatingBusy(false);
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

elements.previousCardButton.addEventListener("click", showPreviousCard);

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

elements.displaySettingsButton.addEventListener("click", openDisplaySettingsModal);
elements.displaySettingsClose.addEventListener("click", closeDisplaySettingsModal);
elements.displaySettingsCancel.addEventListener("click", closeDisplaySettingsModal);
elements.displaySettingsForm.addEventListener("submit", saveDisplaySettings);

elements.displaySettingsModal.addEventListener("click", (event) => {
    if (event.target === elements.displaySettingsModal) {
        closeDisplaySettingsModal();
    }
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
    if (event.key !== "Escape") return;

    if (!elements.displaySettingsModal.hidden) {
        closeDisplaySettingsModal();
        return;
    }

    if (!elements.logoutModal.hidden) {
        closeLogoutModal();
    }
});

loadCurrentCard();
