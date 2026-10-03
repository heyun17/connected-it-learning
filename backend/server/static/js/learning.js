const state = {
    termId: Number(document.body.dataset.initialTermId || 1),
    stage: 1,
    term: null,
    links: [],
    revealed: false,
};

const elements = {
    category: document.querySelector("#category-badge"),
    tags: document.querySelector("#tag-list"),
    stageLabel: document.querySelector("#stage-label"),
    termName: document.querySelector("#term-name"),
    fullNameFront: document.querySelector("#full-name-front"),
    revealButton: document.querySelector("#reveal-button"),
    answerArea: document.querySelector("#answer-area"),
    stageContent: document.querySelector("#stage-content"),
    status: document.querySelector("#status-message"),
    relatedCount: document.querySelector("#related-count"),
    relatedList: document.querySelector("#related-list"),
    stageButtons: [...document.querySelectorAll(".stage-button")],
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

function stageContent(term) {
    if (state.stage === 1) {
        return [
            infoBlock("풀네임", term.full_name),
            infoBlock("사전적 의미", term.dictionary_meaning),
        ].join("");
    }

    if (state.stage === 2) {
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

function renderCard() {
    const term = state.term;
    if (!term) return;

    elements.category.textContent = term.category.name;
    elements.tags.innerHTML = term.tags
        .map((tag) => `<span class="tag">${escapeHtml(tag.name)}</span>`)
        .join("");
    elements.stageLabel.textContent = stageNames[state.stage];
    elements.termName.textContent = term.term;

    const showFullNameOnFront = state.stage !== 3 && Boolean(term.full_name);
    elements.fullNameFront.textContent = showFullNameOnFront ? term.full_name : "";

    elements.stageContent.innerHTML = stageContent(term);
    elements.answerArea.hidden = !state.revealed;
    elements.revealButton.hidden = state.revealed;

    elements.stageButtons.forEach((button) => {
        button.classList.toggle("is-active", Number(button.dataset.stage) === state.stage);
    });
}

function relationDirection(link) {
    if (link.direction === "bidirectional") return "↔";
    if (link.direction === "incoming") return "←";
    return "→";
}

function renderLinks() {
    elements.relatedCount.textContent = String(state.links.length);

    if (state.links.length === 0) {
        elements.relatedList.innerHTML = '<p class="empty-related">연결된 관련 개념이 없습니다.</p>';
        return;
    }

    elements.relatedList.innerHTML = state.links.map((link) => `
        <button type="button" class="related-item" data-term-id="${link.related_term.term_id}">
            <span class="related-item-top">
                <span class="related-term">${escapeHtml(link.related_term.term)}</span>
                <span class="strength">${escapeHtml(link.strength)}</span>
            </span>
            <span class="relation-meta">${relationDirection(link)} ${escapeHtml(link.relation_type)}</span>
            ${link.description ? `<span class="relation-description">${escapeHtml(link.description)}</span>` : ""}
        </button>
    `).join("");

    elements.relatedList.querySelectorAll(".related-item").forEach((button) => {
        button.addEventListener("click", () => {
            loadTerm(Number(button.dataset.termId));
        });
    });
}

async function fetchJson(url) {
    const response = await fetch(url);
    if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail || `요청 실패: ${response.status}`);
    }
    return response.json();
}

async function loadTerm(termId) {
    elements.status.textContent = "";
    elements.termName.textContent = "불러오는 중...";
    elements.answerArea.hidden = true;
    elements.revealButton.hidden = false;

    try {
        const [term, links] = await Promise.all([
            fetchJson(`/api/glossary/${termId}`),
            fetchJson(`/api/glossary/${termId}/links`),
        ]);

        state.termId = termId;
        state.term = term;
        state.links = links;
        state.revealed = false;

        history.replaceState(null, "", `/learn/${termId}`);
        renderCard();
        renderLinks();
    } catch (error) {
        elements.status.textContent = error.message;
        elements.termName.textContent = "용어를 불러오지 못했습니다.";
    }
}

elements.revealButton.addEventListener("click", () => {
    state.revealed = true;
    renderCard();
});

elements.stageButtons.forEach((button) => {
    button.addEventListener("click", () => {
        state.stage = Number(button.dataset.stage);
        state.revealed = false;
        renderCard();
    });
});

loadTerm(state.termId);
