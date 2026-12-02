/**
 * equations-history web UI
 * Terminal-inspired navigation with equation display and visualizations
 */

const API_BASE = '/api';

// State
const state = {
    view: 'browse',
    timelineOrigin: null,
    loading: true,
    currentTopic: null,
    currentEquation: null,
    topics: ['autoencoder', 'bert', 'optimizers', 'regularization', 'loss-functions', 'diffusion', 'entropy', 'quantum', 'biochemistry'],
    equations: {},
    selectedTopicIdx: 0,
    selectedEquationIdx: 0,
};

// Topics mapping: keys are the API route segments
const topicNames = {
    autoencoder: 'Autoencoders',
    bert: 'BERT',
    optimizers: 'Optimizers',
    regularization: 'Regularization',
    'loss-functions': 'Loss Functions',
    diffusion: 'Diffusion Models',
    entropy: 'Entropy & Information',
    quantum: 'Quantum Computing',
    biochemistry: 'Biochemistry',
};

/**
 * Fetch equations from API
 */
async function fetchEquations() {
    await Promise.allSettled(state.topics.map(async topic => {
        const response = await fetch(`${API_BASE}/equations/${topic}`);
        if (!response.ok) throw new Error(`Could not load ${topic}: ${response.status}`);
        state.equations[topic] = await response.json();
    }));
    state.loading = false;
}

function timelineGroups(equations, topics) {
    const years = new Map();
    const undated = [];
    for (const topic of topics) {
        for (const [key, equation] of Object.entries(equations[topic] || {})) {
            const entry = { topic, key, name: equation.name };
            if (!Number.isInteger(equation.year)) {
                undated.push(entry);
            } else {
                if (!years.has(equation.year)) years.set(equation.year, []);
                years.get(equation.year).push(entry);
            }
        }
    }
    return { dated: [...years].sort(([a], [b]) => a - b), undated };
}

function setView(view, { returnToEntry = false } = {}) {
    state.view = view;
    const isTimeline = view === 'timeline';
    document.querySelector('#timeline').hidden = !isTimeline;
    document.querySelector('#equation-view').hidden = isTimeline;
    document.querySelector('.sidebar').hidden = isTimeline;
    document.querySelector('.main').classList.toggle('timeline-mode', isTimeline);
    document.querySelector('#browse-view').setAttribute('aria-pressed', String(!isTimeline));
    document.querySelector('#timeline-view').setAttribute('aria-pressed', String(isTimeline));
    document.querySelector('#back-to-timeline').hidden = !state.timelineOrigin;

    if (isTimeline) {
        renderTimeline();
        if (returnToEntry) {
            const { topic, key } = state.timelineOrigin;
            const entry = [...document.querySelectorAll('.timeline-entry')]
                .find(button => button.dataset.topic === topic && button.dataset.equation === key);
            (entry || document.querySelector('#timeline-topic')).focus();
        }
    }
}

function renderTimeline() {
    const filter = document.querySelector('#timeline-topic').value;
    const summary = document.querySelector('#timeline-summary');
    const list = document.querySelector('#timeline-entries');
    const overview = document.querySelector('#timeline-overview');
    const chart = document.querySelector('#timeline-chart');
    list.replaceChildren();

    if (state.loading) return;
    const topics = filter ? [filter] : state.topics;
    const { dated, undated } = timelineGroups(state.equations, topics);
    const unavailable = topics.filter(topic => !Object.hasOwn(state.equations, topic));
    const count = dated.reduce((total, [, entries]) => total + entries.length, 0) + undated.length;
    summary.textContent = count
        ? `${count} ${count === 1 ? 'equation' : 'equations'} · ${count - undated.length} dated · ${undated.length} undated`
        : unavailable.length ? 'No equations could be loaded for this selection.' : 'No equations match this topic.';
    if (count && unavailable.length) {
        summary.textContent += ` · ${unavailable.length} ${unavailable.length === 1 ? 'topic' : 'topics'} could not be loaded`;
    }

    function addGroup(label, entries, year) {
        const section = document.createElement('section');
        section.className = 'timeline-group';
        const heading = document.createElement('h3');
        heading.textContent = label;
        section.appendChild(heading);
        const items = document.createElement('ul');
        entries.forEach(({ topic, key, name }) => {
            const item = document.createElement('li');
            const button = document.createElement('button');
            button.className = 'timeline-entry';
            button.type = 'button';
            button.dataset.topic = topic;
            button.dataset.equation = key;
            const title = document.createElement('strong');
            title.textContent = name;
            const category = document.createElement('span');
            category.textContent = topicNames[topic];
            button.append(title, category);
            button.addEventListener('click', () => {
                state.timelineOrigin = { topic, key };
                setView('browse');
                selectTopic(topic, key);
                document.querySelector('#equation-detail h2').focus();
            });
            item.appendChild(button);
            items.appendChild(item);
        });
        if (year !== undefined) section.dataset.year = year;
        section.appendChild(items);
        list.appendChild(section);
    }

    dated.forEach(([year, entries]) => addGroup(year, entries, year));
    if (undated.length) addGroup('Undated', undated);
    overview.hidden = !dated.length || !window.Plotly;
    if (!overview.hidden) {
        const years = dated.map(([year]) => String(year));
        drawPlot(chart, theme => ({
            data: [{
                type: 'scatter', mode: 'markers', x: years,
                y: dated.map(([, entries]) => entries.length),
                marker: { color: theme.accent, size: 14 },
                hovertemplate: '%{x}: %{y} dated<extra></extra>',
            }],
            layout: {
                xaxis: { type: 'category', tickangle: 0, fixedrange: true },
                yaxis: { title: 'Equations', dtick: 1, rangemode: 'tozero', fixedrange: true },
                uirevision: filter,
            },
        }), ({ points }) => {
            const entry = list.querySelector(`[data-year="${points[0]?.x}"] .timeline-entry`);
            entry?.focus();
        });
    }
}

function setupTimeline() {
    const filter = document.querySelector('#timeline-topic');
    state.topics.forEach(topic => filter.add(new Option(topicNames[topic], topic)));
    filter.addEventListener('change', renderTimeline);
    document.querySelector('#browse-view').addEventListener('click', () => setView('browse'));
    document.querySelector('#timeline-view').addEventListener('click', () => setView('timeline'));
    document.querySelector('#back-to-timeline').addEventListener('click', () => {
        setView('timeline', { returnToEntry: true });
    });
    document.querySelector('#timeline-entries').addEventListener('keydown', event => {
        const entries = [...document.querySelectorAll('.timeline-entry')];
        const current = entries.indexOf(event.target);
        if (current < 0) return;
        const next = { ArrowDown: current + 1, ArrowUp: current - 1, Home: 0, End: entries.length - 1 }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        entries[Math.max(0, Math.min(next, entries.length - 1))].focus();
    });
}

/**
 * Render topic buttons
 */
function renderTopics() {
    const topicList = document.querySelector('.topic-list');
    topicList.innerHTML = '';

    state.topics.forEach((topic, idx) => {
        const li = document.createElement('li');
        const btn = document.createElement('button');
        btn.className = 'topic-btn';
        btn.textContent = topicNames[topic];
        btn.dataset.topic = topic;

        if (idx === state.selectedTopicIdx) {
            btn.classList.add('active');
        }

        btn.addEventListener('click', () => selectTopic(topic));
        li.appendChild(btn);
        topicList.appendChild(li);
    });
}

/**
 * Render equations for current topic
 */
function renderEquations() {
    const equationList = document.querySelector('#equation-list');
    const equationsSection = document.querySelector('#equations-section');

    if (!state.currentTopic || !state.equations[state.currentTopic]) {
        equationsSection.style.display = 'none';
        return;
    }

    equationsSection.style.display = 'block';
    equationList.innerHTML = '';

    const equations = Object.entries(state.equations[state.currentTopic]);
    equations.forEach(([key, data], idx) => {
        const li = document.createElement('li');
        const btn = document.createElement('button');
        btn.className = 'equation-btn';
        btn.textContent = data.name.length > 30 ? data.name.substring(0, 27) + '...' : data.name;
        btn.dataset.equation = key;
        btn.title = data.name;

        if (idx === state.selectedEquationIdx) {
            btn.classList.add('active');
        }

        btn.addEventListener('click', () => selectEquation(key));
        li.appendChild(btn);
        equationList.appendChild(li);
    });
}

/**
 * Select topic
 */
function selectTopic(topic, key) {
    const restoreFocus = document.activeElement?.matches('.topic-btn, #equation-list button');
    state.currentTopic = topic;
    state.selectedEquationIdx = 0;
    state.selectedTopicIdx = state.topics.indexOf(topic);

    renderTopics();
    if (restoreFocus) document.querySelector('.topic-btn.active')?.focus();

    // Auto-select first equation
    const equations = Object.keys(state.equations[topic] || {});
    if (equations.length > 0) {
        selectEquation(key ?? equations[0]);
    } else {
        state.currentEquation = null;
        renderEquations();
        displayVisualization(null);
        document.querySelector('#equation-detail').textContent = 'No equations could be loaded for this topic.';
    }
}

/**
 * Select equation
 */
function selectEquation(key) {
    if (!state.currentTopic || !state.equations[state.currentTopic]) {
        return;
    }

    const equations = Object.entries(state.equations[state.currentTopic]);
    const equationIdx = equations.findIndex(([k]) => k === key);

    if (equationIdx !== -1) {
        state.currentEquation = key;
        state.selectedEquationIdx = equationIdx;
        const restoreFocus = document.activeElement?.matches('.equation-btn');
        renderEquations();
        if (restoreFocus) document.querySelector('.equation-btn.active')?.focus();
        displayEquation(key);
    }
}

/**
 * Display equation details
 */
function displayEquation(key) {
    const equation = state.equations[state.currentTopic][key];
    const detailDiv = document.getElementById('equation-detail');

    const html = `
        <div class="equation">
            <h2 tabindex="-1">${escapeHtml(equation.name)}</h2>

            <div class="equation-section">
                <h3>Formula</h3>
                <div class="equation-latex">
                    $$${equation.latex}$$
                </div>
            </div>

            <div class="equation-section">
                <h3>Description</h3>
                <p class="equation-description">${escapeHtml(equation.description)}</p>
            </div>

            <div class="equation-section">
                <h3>History</h3>
                <p class="equation-history">${escapeHtml(equation.history)}</p>
            </div>

            <div class="equation-metadata">
                <div class="metadata-item">
                    <div class="metadata-label">Source</div>
                    <div class="metadata-value">
                        <a href="#" class="source-link" data-file="${equation.source.split(':')[0]}" data-line="${equation.source.split(':').pop()}">
                            equations/${equation.source}
                        </a>
                    </div>
                </div>
                <div class="metadata-item">
                    <div class="metadata-label">Concepts</div>
                    <div class="concepts">
                        ${equation.concepts.map(c => `<span class="concept-tag">${escapeHtml(c)}</span>`).join('')}
                    </div>
                </div>
            </div>

            ${equation.citations.length > 0 ? `
                <div class="citations">
                    <h4>Citations</h4>
                    ${equation.citations.map(c => `<p class="citation-item">${escapeHtml(c)}</p>`).join('')}
                </div>
            ` : ''}
        </div>
    `;

    detailDiv.innerHTML = html;

    // Re-render MathJax
    window.MathJax?.typesetPromise?.([detailDiv]).catch(err => console.error('MathJax error:', err));

    // Handle source link click
    detailDiv.querySelector('.source-link')?.addEventListener('click', (e) => {
        e.preventDefault();
        const { file, line } = e.target.dataset;
        // A relative file is a catalog source in math-trace; a bare file name is defined in this repo's equations/.
        const url = file.includes('/')
            ? `https://github.com/baseline0/math-trace/blob/main/${file}#L${line}`
            : `https://github.com/baseline0/equations-history/blob/main/src/equations_history/equations/${file}#L${line}`;
        window.open(url, '_blank');
    });

    // Fetch and display related equations
    displayRelatedEquations(detailDiv.querySelector('.equation'));

    // Show visualizations if available
    displayVisualization(key);
}

/**
 * Fetch and display related equations from taxonomy
 */
async function displayRelatedEquations(equationDiv) {
    if (!state.currentTopic) return;

    try {
        const response = await fetch(`${API_BASE}/taxonomy/${getTaxonomyDomain()}/${getTaxonomyFamily()}/${state.currentEquation}`);
        if (!response.ok) return;

        const taxonomy = await response.json();

        if (!taxonomy.related_equations || taxonomy.related_equations.length === 0) {
            return;
        }

        // Insert related equations section after citations
        if (!equationDiv.isConnected) return;

        const relatedHtml = `
            <div class="related-equations">
                <h3>Related Equations</h3>
                ${taxonomy.related_equations.map(related => `
                    <div class="relation-card">
                        <div class="relation-header">
                            <strong>${related.target_name}</strong>
                            <span class="relation-kind">${formatRelationshipKind(related.relationship.kind)}</span>
                            <span class="relation-strength ${related.relationship.strength.replace('_', '-')}">${formatRelationshipStrength(related.relationship.strength)}</span>
                        </div>

                        <p class="relation-description">${escapeHtml(related.relationship.definition)}</p>

                        ${Object.keys(related.parameter_mapping).length > 0 ? `
                            <div class="parameter-mapping">
                                <h4>Parameter Correspondence</h4>
                                <table class="mapping-table">
                                    <tr>
                                        <th>This System</th>
                                        <th>Target System</th>
                                        <th>Interpretation</th>
                                    </tr>
                                    ${Object.values(related.parameter_mapping).map(mapping => `
                                        <tr>
                                            <td><code>${escapeHtml(mapping.source_param)}</code> (${escapeHtml(mapping.source_name)})</td>
                                            <td><code>${escapeHtml(mapping.target_param)}</code> (${escapeHtml(mapping.target_name)})</td>
                                            <td>${escapeHtml(mapping.interpretation)}</td>
                                        </tr>
                                    `).join('')}
                                </table>
                            </div>
                        ` : ''}

                        ${related.normalized_form_source ? `
                            <div class="normalized-forms">
                                <h4>Normalized Forms</h4>
                                <div class="form-pair">
                                    <div class="form-item">
                                        <small>This System</small>
                                        <div class="equation-latex">$$${related.normalized_form_source}$$</div>
                                    </div>
                                    <div class="form-item">
                                        <small>Target System</small>
                                        <div class="equation-latex">$$${related.normalized_form_target}$$</div>
                                    </div>
                                </div>
                            </div>
                        ` : ''}

                        ${related.relationship.formal_proof ? `
                            <div class="formal-proof">
                                <a href="${related.relationship.formal_proof_url || '#'}" class="proof-link" target="_blank">
                                    📐 View formal proof in math-trace
                                </a>
                            </div>
                        ` : ''}
                    </div>
                `).join('')}
            </div>
        `;

        equationDiv.insertAdjacentHTML('afterend', relatedHtml);

        // Re-render MathJax for normalized forms
        window.MathJax?.typesetPromise?.().catch(err => console.error('MathJax error:', err));
    } catch (error) {
        console.error('Failed to fetch related equations:', error);
    }
}

/**
 * Map topic to taxonomy domain/family
 */
function getTaxonomyDomain() {
    // For now, map topic to domain
    const domainMap = {
        'autoencoder': 'ml_math',
        'bert': 'ml_math'
    };
    return domainMap[state.currentTopic] || state.currentTopic;
}

function getTaxonomyFamily() {
    return state.currentTopic;
}

/**
 * Format relationship kind for display
 */
function formatRelationshipKind(kind) {
    const labels = {
        'analogy': '🔄 Analogy',
        'parameter_correspondence': '↔️ Parameter Correspondence',
        'model_equivalence': '≡ Model Equivalence',
        'isomorphism': '≅ Isomorphism',
        'simulation': '→ Simulation',
        'shared_structure': '📐 Shared Structure',
        'shared_hamiltonian_pattern': '⚡ Hamiltonian Pattern',
        'historical_relation': '📜 Historical',
        'prerequisite': '📚 Prerequisite',
        'application': '🛠 Application'
    };
    return labels[kind] || kind;
}

/**
 * Format relationship strength for display
 */
function formatRelationshipStrength(strength) {
    const labels = {
        'informal': 'Informal',
        'structural': 'Structural',
        'proven_equivalence': 'Proven ✓'
    };
    return labels[strength] || strength;
}

const plots = new Map();
const colorScheme = window.matchMedia('(prefers-color-scheme: light)');
colorScheme.addEventListener('change', () => {
    for (const [container, plot] of plots) {
        if (container.getClientRects().length) queuePlot(container, plot);
    }
});

function drawPlot(container, figure, onClick) {
    if (!window.Plotly) {
        container.textContent = 'The interactive chart could not be loaded.';
        return;
    }
    if (!plots.has(container)) {
        const plot = {};
        plot.observer = new ResizeObserver(() => queuePlot(container, plot));
        plot.observer.observe(container);
        plots.set(container, plot);
    }
    const plot = plots.get(container);
    Object.assign(plot, { figure, onClick });
    queuePlot(container, plot);
}

function queuePlot(container, plot) {
    if (plot.frame || plot.busy || !container.getClientRects().length) {
        if (plot.busy) plot.pending = true;
        return;
    }
    plot.frame = requestAnimationFrame(async () => {
        plot.frame = 0;
        if (!container.getClientRects().length) return;
        const style = getComputedStyle(container);
        const color = name => style.getPropertyValue(name).trim();
        const theme = { accent: color('--accent') };
        const { data, layout } = plot.figure(theme);
        const axis = { gridcolor: color('--chart-grid'), zerolinecolor: color('--chart-grid'), automargin: true };
        plot.busy = true;
        try {
            await Plotly.react(container, data, {
                autosize: true,
                paper_bgcolor: 'transparent',
                plot_bgcolor: 'transparent',
                font: { color: color('--text-primary'), family: 'system-ui, sans-serif', size: 12 },
                margin: { l: 45, r: 16, t: 16, b: 45 },
                uirevision: container.id,
                ...layout,
                xaxis: { ...axis, ...layout.xaxis },
                yaxis: { ...axis, ...layout.yaxis },
            }, { displayModeBar: false, scrollZoom: false });
            if (plot.onClick && !plot.clickBound && !plot.disposed) {
                container.on('plotly_click', event => plot.onClick(event));
                plot.clickBound = true;
            }
        } catch (error) {
            console.error('Could not render chart:', error);
        } finally {
            plot.busy = false;
            if (plot.disposed) {
                Plotly.purge(container);
            } else if (plot.pending) {
                plot.pending = false;
                queuePlot(container, plot);
            }
        }
    });
}

function disposePlot(container) {
    const plot = plots.get(container);
    if (!plot) return;
    cancelAnimationFrame(plot.frame);
    plot.observer.disconnect();
    if (plot.busy) {
        plot.disposed = true;
    } else {
        Plotly.purge(container);
    }
    plots.delete(container);
}

const equationCharts = {
    'autoencoder/vae_elbo': {
        id: 'latent-viz',
        title: 'VAE latent space',
        caption: 'A two dimensional slice of a standard Gaussian prior, with the remaining coordinates set to zero. Color shows log density.',
        control: { title: 'Latent dimensions', min: 2, max: 10, label: value => `${value}D` },
        figure: dims => {
            const values = Array.from({ length: 41 }, (_, i) => (i - 20) / 8);
            return {
                data: [{
                    type: 'heatmap',
                    x: values,
                    y: values,
                    z: values.map(y => values.map(x => -(x * x + y * y + dims * Math.log(2 * Math.PI)) / 2)),
                    zmin: -16,
                    zmax: -1.8,
                    colorscale: 'Viridis',
                    colorbar: { thickness: 12 },
                    hovertemplate: 'z₁ %{x}, z₂ %{y}<br>Log density %{z:.2f}<extra></extra>',
                }],
                layout: { xaxis: { title: 'z₁' }, yaxis: { title: 'z₂', scaleanchor: 'x' } },
            };
        },
    },
    'bert/scaled_dot_product_attention': {
        id: 'attention-viz',
        title: 'Attention weights',
        caption: 'Synthetic attention patterns. Each row shows how one query distributes its attention across the keys.',
        control: { title: 'Attention head', min: 1, max: 8, label: value => `Head ${value}` },
        figure: head => {
            const positions = Array.from({ length: 10 }, (_, i) => i + 1);
            const offset = [0, -1, 1, -2, 2, -3, 3, 0][head - 1];
            return {
                data: [{
                    type: 'heatmap',
                    x: positions,
                    y: positions,
                    z: positions.map(query => {
                        const center = Math.min(10, Math.max(1, query + offset));
                        const weights = positions.map(key => Math.exp(-Math.abs(key - center) / (head === 8 ? 2.5 : 0.9)));
                        const total = weights.reduce((a, b) => a + b, 0);
                        return weights.map(weight => weight / total);
                    }),
                    zmin: 0,
                    zmax: 1,
                    colorscale: 'Cividis',
                    colorbar: { thickness: 12 },
                    hovertemplate: 'Query %{y} → Key %{x}<br>Weight %{z:.1%}<extra></extra>',
                }],
                layout: {
                    xaxis: { title: 'Key position', dtick: 1 },
                    yaxis: { title: 'Query position', dtick: 1, autorange: 'reversed' },
                },
            };
        },
    },
    'bert/masked_language_modeling_loss': {
        id: 'mlm-loss-viz',
        title: 'Masked language modeling loss',
        caption: 'An illustrative training run. Hover or tap the curve to inspect loss at a specific step.',
        figure: (_, theme) => {
            const steps = Array.from({ length: 100 }, (_, i) => i + 1);
            return {
                data: [{
                    type: 'scatter',
                    mode: 'lines',
                    x: steps,
                    y: steps.map(step => 1 + 4 * Math.exp(-step / 20) + 0.06 * Math.sin(step * 2.1)),
                    line: { color: theme.accent, width: 3 },
                    hovertemplate: 'Step %{x}<br>Loss %{y:.3f}<extra></extra>',
                }],
                layout: { xaxis: { title: 'Training step' }, yaxis: { title: 'Loss' } },
            };
        },
    },
};

function displayVisualization(key) {
    const region = document.querySelector('#visualization');
    const previous = region.querySelector('.viz-container');
    if (previous) disposePlot(previous);

    const chart = equationCharts[`${state.currentTopic}/${key}`];
    region.hidden = !chart;
    region.replaceChildren();
    if (!chart) return;

    const { id, title, caption, control, figure } = chart;
    region.innerHTML = `
        <h3 id="${id}-title">${title}</h3>
        <p class="viz-caption" id="${id}-caption">${caption}</p>
        ${control ? `
            <div class="viz-controls">
                <label for="${id}-control">${control.title}</label>
                <input type="range" id="${id}-control" min="${control.min}" max="${control.max}" value="${control.min}">
                <output for="${id}-control" aria-hidden="true"></output>
            </div>
        ` : ''}
        <div id="${id}" class="viz-container" role="img" aria-labelledby="${id}-title" aria-describedby="${id}-caption"></div>
    `;
    const container = region.querySelector('.viz-container');
    const slider = region.querySelector('input');
    const output = region.querySelector('output');
    function update() {
        const value = slider?.valueAsNumber;
        if (slider) {
            output.value = control.label(value);
            slider.setAttribute('aria-valuetext', output.value);
        }
        drawPlot(container, theme => figure(value, theme));
    }
    slider?.addEventListener('input', update);
    update();
}

/**
 * Keyboard navigation
 */
function setupKeyboardNavigation() {
    document.addEventListener('keydown', (e) => {
        if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey ||
            document.querySelector('#help-modal').open) return;
        if (e.target.closest('input, select, textarea, [contenteditable], .viz-container')) return;
        if (e.key === '?') {
            e.preventDefault();
            document.querySelector('#help-modal').showModal();
            return;
        }
        if (state.view === 'timeline' || e.target.closest('a, .view-nav, .back-link')) return;
        switch (e.key) {
            case 'ArrowUp':
                e.preventDefault();
                navigateEquationUp();
                break;
            case 'ArrowDown':
                e.preventDefault();
                navigateEquationDown();
                break;
            case 'ArrowLeft':
                e.preventDefault();
                navigateTopicLeft();
                break;
            case 'ArrowRight':
                e.preventDefault();
                navigateTopicRight();
                break;
            case 'c':
            case 'C':
                if (state.currentEquation && state.equations[state.currentTopic]) {
                    const latex = state.equations[state.currentTopic][state.currentEquation].latex;
                    navigator.clipboard.writeText(latex);
                }
                break;
        }
    });
}

function navigateEquationUp() {
    if (!state.currentTopic || !state.equations[state.currentTopic]) return;
    const equations = Object.keys(state.equations[state.currentTopic]);
    state.selectedEquationIdx = (state.selectedEquationIdx - 1 + equations.length) % equations.length;
    selectEquation(equations[state.selectedEquationIdx]);
}

function navigateEquationDown() {
    if (!state.currentTopic || !state.equations[state.currentTopic]) return;
    const equations = Object.keys(state.equations[state.currentTopic]);
    state.selectedEquationIdx = (state.selectedEquationIdx + 1) % equations.length;
    selectEquation(equations[state.selectedEquationIdx]);
}

function navigateTopicLeft() {
    state.selectedTopicIdx = (state.selectedTopicIdx - 1 + state.topics.length) % state.topics.length;
    selectTopic(state.topics[state.selectedTopicIdx]);
}

function navigateTopicRight() {
    state.selectedTopicIdx = (state.selectedTopicIdx + 1) % state.topics.length;
    selectTopic(state.topics[state.selectedTopicIdx]);
}

function setupHelpModal() {
    const modal = document.querySelector('#help-modal');
    document.querySelector('#show-help').addEventListener('click', () => modal.showModal());
    modal.querySelector('.close').addEventListener('click', () => modal.close());
}

/**
 * Escape HTML for safety
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * Initialize app
 */
async function init() {
    setupTimeline();
    setupKeyboardNavigation();
    setupHelpModal();
    await fetchEquations();
    const initialTopic = state.topics.find(topic => Object.keys(state.equations[topic] || {}).length);
    if (initialTopic) {
        selectTopic(initialTopic);
    } else {
        renderTopics();
        document.querySelector('#equation-detail').textContent = 'No equations could be loaded. Try reloading the page.';
    }
    if (state.view === 'timeline') renderTimeline();
}

// Start app when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}
