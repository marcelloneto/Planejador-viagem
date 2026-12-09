const DOMINIOS_MAPA_PERMITIDOS = [
    "google.com",
    "google.com.br",
    "openstreetmap.org",
    "bing.com",
];

function escapeHtml(texto) {
    return String(texto ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function extrairUrlEmbedSegura(valor) {
    const bruto = String(valor || "").trim();
    if (!bruto) return null;

    const matchIframe = bruto.match(/<iframe[^>]+src=["']([^"']+)["']/i);
    const candidato = matchIframe ? matchIframe[1].trim() : bruto;

    try {
        const parsed = new URL(candidato);
        if (parsed.protocol !== "https:") return null;
        const host = parsed.hostname.toLowerCase();
        const permitido = DOMINIOS_MAPA_PERMITIDOS.some(
            (dom) => host === dom || host.endsWith(`.${dom}`)
        );
        return permitido ? parsed.toString() : null;
    } catch {
        return null;
    }
}

function mostrarAlertaSimulador(mensagem) {
    const box = document.getElementById("simulador-alerta-dinamico");
    const texto = document.getElementById("simulador-alerta-texto");
    if (box && texto) {
        texto.textContent = mensagem;
        box.classList.remove("d-none");
        box.classList.add("show");
    } else {
        alert(mensagem);
    }
}

function ocultarAlertaSimulador() {
    const box = document.getElementById("simulador-alerta-dinamico");
    if (box) {
        box.classList.remove("show");
        box.classList.add("d-none");
    }
}

async function enviarAlteracaoAgenda(url, campos) {
    let ids = [];
    while (true) {
        const resposta = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF_TOKEN },
            body: JSON.stringify({ ...campos, substituir_conflitos: ids }),
        });
        const dados = await resposta.json();
        if (resposta.status !== 409 || !dados.conflitos?.length) {
            if (resposta.ok && ids.length) window.location.reload();
            return dados;
        }
        const lista = dados.conflitos.map((item) => `• ${item.titulo} · ${item.inicio} a ${item.fim}`).join("\n");
        if (!window.confirm(`Já há itens ativos no mesmo período.\n\n${lista}\n\nDesativar esses itens e manter este ativo?`)) {
            return { ok: false, erro: "Edite o item para ajustar as datas ou horários." };
        }
        ids = dados.conflitos.map((item) => item.id);
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const btnFecharAlerta = document.getElementById("btn-fechar-alerta-dinamico");
    if (btnFecharAlerta) {
        btnFecharAlerta.addEventListener("click", ocultarAlertaSimulador);
    }

    const dadosScript = document.getElementById("simulacao-data");
    if (dadosScript) {
        try {
            renderizarSimulacao(JSON.parse(dadosScript.textContent));
        } catch (err) {
            console.error("Erro ao carregar dados iniciais do simulador:", err);
        }
    }

    // 1. Toggle de Deslocamento, Hospedagem e Passeio (com rollback em caso de erro)
    document.querySelectorAll(".toggle-item").forEach((checkbox) => {
        checkbox.addEventListener("change", async (e) => {
            const el = e.target;
            const tipo = el.dataset.tipo;
            const id = el.dataset.id;
            const selecionado = el.checked;
            const estadoAnterior = !selecionado;
            const card = document.getElementById(`card-${tipo}-${id}`);

            const aplicarVisual = (ativo) => {
                if (card) {
                    card.classList.toggle("card-ativo", ativo);
                    card.classList.toggle("card-inativo", !ativo);
                }
            };

            ocultarAlertaSimulador();
            aplicarVisual(selecionado);
            el.disabled = true;

            try {
                const data = await enviarAlteracaoAgenda(
                    `/simulador/api/viagem/${VIAGEM_ID}/toggle/`, { tipo, id, selecionado },
                );
                if (!data.ok) {
                    el.checked = estadoAnterior;
                    aplicarVisual(estadoAnterior);
                    mostrarAlertaSimulador(data.erro || "Não foi possível atualizar o item.");
                    return;
                }

                renderizarSimulacao(data.simulacao);
            } catch (err) {
                console.error("Erro ao alternar item:", err);
                el.checked = estadoAnterior;
                aplicarVisual(estadoAnterior);
                mostrarAlertaSimulador("Erro de comunicação ao atualizar o item.");
            } finally {
                el.disabled = false;
            }
        });
    });

    // 2. Alteração dinâmica da quantidade de diárias no inventário flexível
    document.querySelectorAll(".input-diarias-hotel").forEach((input) => {
        input.addEventListener("change", async (e) => {
            const el = e.target;
            const hotelId = el.dataset.hotelId;
            const valorAnterior = el.dataset.valorAnterior || el.defaultValue || "1";
            const quantidade_diarias = Math.max(1, parseInt(el.value, 10) || 1);
            el.value = String(quantidade_diarias);

            ocultarAlertaSimulador();
            el.disabled = true;

            try {
                const data = await enviarAlteracaoAgenda(
                    `/simulador/api/viagem/${VIAGEM_ID}/hotel/${hotelId}/diarias/`, { quantidade_diarias },
                );
                if (!data.ok) {
                    el.value = valorAnterior;
                    mostrarAlertaSimulador(data.erro || "Não foi possível atualizar as diárias.");
                    return;
                }

                el.dataset.valorAnterior = String(quantidade_diarias);
                const labelCusto = document.getElementById(`custo-hotel-${hotelId}`);
                if (labelCusto) {
                    labelCusto.textContent = formatarBRL(data.custo_hotel);
                }
                renderizarSimulacao(data.simulacao);
            } catch (err) {
                console.error("Erro ao atualizar diárias:", err);
                el.value = valorAnterior;
                mostrarAlertaSimulador("Erro de comunicação ao atualizar as diárias.");
            } finally {
                el.disabled = false;
            }
        });
    });

    // 3. Modal de Mapa em iframe (validando URL segura)
    const modalMapaEl = document.getElementById("modalMapa");
    const iframeMapa = document.getElementById("iframeMapa");

    if (modalMapaEl && iframeMapa) {
        modalMapaEl.addEventListener("hidden.bs.modal", () => {
            iframeMapa.src = "";
        });
    }

    document.querySelectorAll(".btn-ver-mapa").forEach((btn) => {
        btn.addEventListener("click", () => {
            const urlSegura = extrairUrlEmbedSegura(btn.dataset.url);
            if (!urlSegura) {
                mostrarAlertaSimulador(
                    "URL de mapa inválida ou não permitida. Use uma URL HTTPS de embed do Google Maps, OpenStreetMap ou Bing Maps."
                );
                return;
            }
            document.getElementById("modalMapaTitulo").textContent = btn.dataset.nome || "Localização";
            if (iframeMapa) iframeMapa.src = urlSegura;
            if (modalMapaEl) new bootstrap.Modal(modalMapaEl).show();
        });
    });
});

function formatarBRL(valor) {
    return Number(valor || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function renderizarSimulacao(sim) {
    const avisos = document.getElementById("avisos-planejamento");
    if (avisos) {
        avisos.replaceChildren(...(sim.avisos_planejamento || []).map((mensagem) => {
            const item = document.createElement("li");
            item.textContent = mensagem;
            return item;
        }));
        avisos.classList.toggle("d-none", avisos.childElementCount === 0);
    }
    const r = sim.resumo;
    document.getElementById("resumo-total").textContent = formatarBRL(r.custo_total_geral);
    document.getElementById("resumo-pessoa").textContent = formatarBRL(r.custo_por_pessoa);
    document.getElementById("resumo-trajetos").textContent = formatarBRL(r.custo_deslocamentos);
    document.getElementById("resumo-hospedagem").textContent = formatarBRL(r.custo_hospedagens);
    document.getElementById("resumo-passeios").textContent = formatarBRL(r.custo_passeios);
    const outros = (
        Math.round(r.custo_total_geral * 100) - Math.round(r.custo_deslocamentos * 100)
        - Math.round(r.custo_hospedagens * 100) - Math.round(r.custo_passeios * 100)
    ) / 100;
    document.getElementById("resumo-outros").textContent = formatarBRL(outros);
    document.getElementById("resumo-outros-card").classList.toggle("d-none", outros === 0);
    document.getElementById("resumo-util").textContent = `${r.tempo_total_util_h}h útil`;
    document.getElementById("resumo-transito").textContent = `${r.tempo_total_transito_h}h transp.`;

    // Atualiza indicadores de quilometragem no topo
    const elKmTotal = document.getElementById("resumo-km-total");
    const elKmCarro = document.getElementById("resumo-km-carro");
    if (elKmTotal && r.km_total_geral !== undefined) {
        elKmTotal.textContent = `${r.km_total_geral} km`;
    }
    if (elKmCarro && r.km_carro !== undefined) {
        elKmCarro.textContent = `(${r.km_carro} km carro)`;
    }

    // Atualiza painel de quilometragem por período e por dia
    const painelDist = document.getElementById("painel-distancias-periodo");
    if (painelDist && sim.distancias) {
        const d = sim.distancias;
        if (d.km_total_geral > 0) {
            const diasBadges = d.por_dia
                .map(
                    (item) =>
                        `<span class="badge bg-light text-dark border me-1">${escapeHtml(item.data)}: <strong>${escapeHtml(item.km)} km</strong></span>`
                )
                .join("");

            painelDist.innerHTML = `
                <div class="card shadow-sm mb-2">
                    <div class="card-body py-2 px-3">
                        <div class="d-flex flex-wrap justify-content-between align-items-center small">
                            <div>
                                <strong><i class="bi bi-signpost-split me-1"></i>Quilometragem no Período:</strong>
                                Ida: <strong>${escapeHtml(d.por_periodo.ida)} km</strong> |
                                Internos: <strong>${escapeHtml(d.por_periodo.deslocamentos_internos)} km</strong> |
                                Volta: <strong>${escapeHtml(d.por_periodo.volta)} km</strong>
                            </div>
                            <div class="text-muted">Média/dia rodado: <strong>${escapeHtml(d.media_km_por_dia_rodado)} km</strong></div>
                        </div>
                        ${diasBadges ? `<div class="mt-1">${diasBadges}</div>` : ""}
                    </div>
                </div>
            `;
        } else {
            painelDist.innerHTML = "";
        }
    }

    // Renderiza Estadias por Destino e Alertas de Diárias/Check-in
    const containerEstadias = document.getElementById("container-estadias");
    containerEstadias.innerHTML = "";
    sim.estadias_destinos.forEach((est) => {
        const alertasHtml = est.alertas
            .map(
                (a) =>
                    `<div class="text-danger small"><i class="bi bi-exclamation-triangle me-1"></i>${escapeHtml(a)}</div>`
            )
            .join("");
        containerEstadias.innerHTML += `
            <div class="col-md-4">
                <div class="card border-primary h-100">
                    <div class="card-body py-2 px-3">
                        <div class="d-flex justify-content-between">
                            <strong>${escapeHtml(est.cidade_nome)}</strong>
                            <span class="badge bg-primary">${escapeHtml(est.horas_uteis)}h (${escapeHtml(est.dias_equivalentes)}d)</span>
                        </div>
                        <div class="small text-muted">${escapeHtml(est.chegada)} até ${escapeHtml(est.saida)}</div>
                        <div class="small mt-1">Noites cobertas: <strong>${escapeHtml(est.noites_cobertas)}/${escapeHtml(est.noites_reais)}</strong> | Diárias selecionadas: <strong>${escapeHtml(est.diarias_selecionadas)}</strong></div>
                        ${alertasHtml}
                    </div>
                </div>
            </div>
        `;
    });

    // Renderiza Grade de 24 Divisões por Dia
    const gradeContainer = document.getElementById("grade-cronograma-24h");
    gradeContainer.innerHTML = "";

    if (!sim.cronograma_dias || sim.cronograma_dias.length === 0) {
        gradeContainer.innerHTML = `<p class="text-muted small p-3">Ative pelo menos um deslocamento ou passeio para visualizar o cronograma de 24 horas.</p>`;
        return;
    }

    sim.cronograma_dias.forEach((dia) => {
        const slotsHtml = dia.horas
            .map((h) => {
                const statusSeguro = escapeHtml(h.status);
                const horaSegura = escapeHtml(h.hora);
                const tituloSeguro = escapeHtml(h.titulo);
                const detalheSeguro = escapeHtml(h.detalhe);
                return `
                <div class="slot-hora status-${statusSeguro}" title="${horaSegura} - ${tituloSeguro} ${detalheSeguro}">
                    <strong>${horaSegura}</strong> ${tituloSeguro}
                </div>`;
            })
            .join("");

        gradeContainer.innerHTML += `
            <div class="border rounded bg-white" style="min-width: 165px; flex: 1;">
                <div class="bg-light text-center py-1 border-bottom fw-bold small">
                    ${escapeHtml(dia.dia_semana)} - ${escapeHtml(dia.data)}
                </div>
                ${slotsHtml}
            </div>
        `;
    });
}
