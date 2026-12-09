function configurarHorarioChegada(formEl) {
    const saida = formEl.querySelector('[name="data_hora_saida"]');
    const chegada = formEl.querySelector('[name="data_hora_chegada"]');
    if (!saida || !chegada) return;

    const ajustar = () => {
        chegada.disabled = !saida.value;
        const partida = Date.parse(`${saida.value}Z`);
        chegada.min = Number.isFinite(partida) ? new Date(partida + 60_000).toISOString().slice(0, 16) : "";
        if (saida.value && chegada.value < saida.value) chegada.value = "";
    };
    saida.addEventListener("input", ajustar);
    saida.addEventListener("change", ajustar);
    chegada.addEventListener("focus", () => {
        if (!chegada.value && saida.value) chegada.value = saida.value;
    });
    ajustar();
}

function configurarVisibilidadeDeslocamento(formEl, { modoModal }) {
    if (!formEl) return;
    const selMeio = formEl.querySelector('[name="meio_transporte"]');
    if (!selMeio) return;

    const CAMPOS_AEROPORTO = ["origem_aeroporto", "destino_aeroporto"];
    const CAMPOS_PASSAGEM = ["valor_passagem_unitaria", "taxas_extras"];
    const CAMPOS_CARRO = [
        "veiculo",
        "tipo_combustivel",
        "distancia_km",
        "consumo_manual_km_l",
        "preco_combustivel_litro",
        "preco_alcool_litro",
        "valor_pedagios",
    ];
    const CAMPOS_ALUGUEL = ["valor_diaria_aluguel", "dias_aluguel"];

    const toggleWrapper = (nomes, mostrar) => {
        nomes.forEach((nome) => {
            const wrapper = formEl.querySelector(`#wrapper-${nome}`);
            if (wrapper) wrapper.classList.toggle("d-none", !mostrar);
        });
    };

    const atualizar = () => {
        const meio = selMeio.value;
        const ehAviao = meio === "AVIAO";
        const ehOnibus = meio === "ONIBUS";
        const ehPassagem = ehAviao || ehOnibus;
        const ehCarroProprio = meio === "CARRO_PROPRIO";
        const ehCarroAlugado = meio === "CARRO_ALUGADO";
        const ehCarro = ehCarroProprio || ehCarroAlugado;

        if (modoModal) {
            const blocoPassagem = formEl.querySelector("#bloco-passagem");
            const blocoAeroportos = formEl.querySelector("#bloco-aeroportos-modal");
            const blocoCarro = formEl.querySelector("#bloco-carro");
            const blocoAluguel = formEl.querySelector("#bloco-aluguel-modal");

            if (blocoPassagem) blocoPassagem.classList.toggle("d-none", !ehPassagem);
            if (blocoAeroportos) blocoAeroportos.classList.toggle("d-none", !ehAviao);
            if (blocoCarro) blocoCarro.classList.toggle("d-none", !ehCarro);
            if (blocoAluguel) blocoAluguel.classList.toggle("d-none", !ehCarroAlugado);
        } else {
            toggleWrapper(CAMPOS_AEROPORTO, ehAviao);
            toggleWrapper(CAMPOS_PASSAGEM, ehPassagem);
            toggleWrapper(CAMPOS_CARRO, ehCarro);
            toggleWrapper(CAMPOS_ALUGUEL, ehCarroAlugado);

            const btnRecalcular = document.getElementById("btn-recalcular-rota");
            if (btnRecalcular) btnRecalcular.classList.toggle("d-none", !ehCarro);
        }
    };

    selMeio.addEventListener("change", atualizar);
    atualizar();
}

function configurarRecalculoRota(formEl, { btnEl, statusEl }) {
    if (!formEl) return;

    const urlBase =
        typeof URL_API_DISTANCIA !== "undefined" && URL_API_DISTANCIA
            ? URL_API_DISTANCIA
            : "/lugares/api/distancia/";

    const getCampo = (nome) => formEl.querySelector(`[name="${nome}"]`);

    const formatarDuracao = (horas) => {
        const totalMin = Math.round(Number(horas || 0) * 60);
        const h = Math.floor(totalMin / 60);
        const m = totalMin % 60;
        if (totalMin <= 0) return "";
        if (h === 0) return `${m}min`;
        if (m === 0) return `${h}h`;
        return `${h}h ${m}min`;
    };

    const consultarRota = async (forcar) => {
        const origemEl = getCampo("origem_cidade");
        const destinoEl = getCampo("destino_cidade");
        const distEl = getCampo("distancia_km");
        const pedEl = getCampo("valor_pedagios");

        if (!origemEl || !destinoEl || !origemEl.value || !destinoEl.value) {
            if (forcar && statusEl) {
                statusEl.textContent = "Selecione origem e destino primeiro.";
            }
            return;
        }

        const origemPonto = origemEl.value === formEl.dataset.origemCidade ? formEl.dataset.origemPlace : "";
        const destinoPonto = destinoEl.value === formEl.dataset.destinoCidade ? formEl.dataset.destinoPlace : "";
        if (origemEl.value === destinoEl.value && !origemPonto && !destinoPonto) {
            if (statusEl) {
                statusEl.textContent = "Origem e destino são iguais.";
            }
            return;
        }

        if (btnEl) btnEl.disabled = true;
        if (statusEl) statusEl.textContent = "Calculando rota...";

        try {
            const params = new URLSearchParams({
                origem_id: origemEl.value,
                destino_id: destinoEl.value,
                forcar: forcar ? "1" : "0",
            });
            if (origemPonto) params.set("origem_place_id", origemPonto);
            if (destinoPonto) params.set("destino_place_id", destinoPonto);
            const resp = await fetch(`${urlBase}?${params.toString()}`);
            const data = await resp.json();

            if (!resp.ok || !data.ok) {
                throw new Error(data.erro || "Não foi possível calcular a rota.");
            }

            if (distEl && data.distancia_km !== undefined) {
                distEl.value = data.distancia_km;
            }
            if (pedEl && data.valor_pedagios !== undefined) {
                const atualPed = parseFloat(String(pedEl.value || "").replace(",", ".")) || 0;
                if (data.pedagios_disponiveis || atualPed <= 0) {
                    pedEl.value = data.valor_pedagios;
                }
            }
            if (statusEl) {
                const durTxt = formatarDuracao(data.duracao_horas);
                const pedMostrado = pedEl ? parseFloat(String(pedEl.value || "0").replace(",", ".")) || 0 : Number(data.valor_pedagios || 0);
                const resumo = `${data.distancia_km} km${durTxt ? ` · ~${durTxt}` : ""} · Pedágio R$ ${pedMostrado.toFixed(2)} (${data.fonte})`;
                statusEl.textContent = data.aviso ? `${resumo} — Aviso: ${data.aviso}` : resumo;
            }
        } catch (err) {
            console.error("[Rota Rodoviária]", err);
            if (statusEl) statusEl.textContent = `Erro: ${err.message}`;
        } finally {
            if (btnEl) btnEl.disabled = false;
        }
    };

    if (btnEl && btnEl.dataset.rotaBound !== "1") {
        btnEl.dataset.rotaBound = "1";
        btnEl.addEventListener("click", () => consultarRota(true));
    }

    const tentarAutoCalculo = () => {
        const meioEl = getCampo("meio_transporte");
        const distEl = getCampo("distancia_km");
        const origemEl = getCampo("origem_cidade");
        const destinoEl = getCampo("destino_cidade");
        const ehCarro = meioEl && (meioEl.value === "CARRO_PROPRIO" || meioEl.value === "CARRO_ALUGADO");
        const distAtual = distEl ? parseFloat(String(distEl.value || "").replace(",", ".")) : 0;
        if (
            ehCarro &&
            origemEl &&
            destinoEl &&
            origemEl.value &&
            destinoEl.value &&
            origemEl.value !== destinoEl.value &&
            (!distAtual || Number.isNaN(distAtual) || distAtual <= 0)
        ) {
            consultarRota(false);
        }
    };

    const origemEl = getCampo("origem_cidade");
    const destinoEl = getCampo("destino_cidade");
    const meioEl = getCampo("meio_transporte");
    if (origemEl) origemEl.addEventListener("change", tentarAutoCalculo);
    if (destinoEl) destinoEl.addEventListener("change", tentarAutoCalculo);
    if (meioEl) meioEl.addEventListener("change", tentarAutoCalculo);
}

function configurarLeitorDeslocamentoIA({ url, formEl, inputEl, btnEl, statusEl, modalEl }) {
    if (!url || !formEl || !inputEl || !btnEl) {
        return;
    }

    if (btnEl.dataset.iaBound === "1") return;
    btnEl.dataset.iaBound = "1";

    if (modalEl && statusEl) {
        modalEl.addEventListener("shown.bs.modal", () => {
            inputEl.value = "";
            statusEl.textContent = "";
        });
    }

    const getCampo = (nome) => formEl.querySelector(`[name="${nome}"]`);

    const preencherSeDisponivel = (nome, valor) => {
        if (valor === null || valor === undefined || valor === "") return;
        const el = getCampo(nome);
        if (!el) return;

        if (el.tagName === "SELECT") {
            const valStr = String(valor);
            const existeOpcao = Array.from(el.options).some((opt) => opt.value === valStr);
            if (existeOpcao && !el.value) {
                el.value = valStr;
                el.dispatchEvent(new Event("change", { bubbles: true }));
            }
        } else if (el.type === "number") {
            const atual = parseFloat(el.value);
            if (!el.value || Number.isNaN(atual) || atual === 0) {
                el.value = String(valor);
                el.dispatchEvent(new Event("input", { bubbles: true }));
                el.dispatchEvent(new Event("change", { bubbles: true }));
            }
        } else {
            if (!el.value || !el.value.trim()) {
                el.value = String(valor);
                el.dispatchEvent(new Event("input", { bubbles: true }));
                el.dispatchEvent(new Event("change", { bubbles: true }));
            }
        }
    };

    btnEl.addEventListener("click", async (e) => {
        e.preventDefault();

        if (!inputEl.files || !inputEl.files[0]) {
            if (statusEl) statusEl.textContent = "Selecione uma imagem primeiro.";
            return;
        }

        const nomesCampos = [
            "meio_transporte",
            "origem_cidade",
            "destino_cidade",
            "origem_aeroporto",
            "destino_aeroporto",
            "companhia_ou_descricao",
            "data_hora_saida",
            "data_hora_chegada",
            "valor_passagem_unitaria",
            "taxas_extras",
        ];

        const camposExistentes = {};
        for (const nome of nomesCampos) {
            const el = getCampo(nome);
            if (el && el.value && String(el.value).trim() !== "" && el.value !== "0.00" && el.value !== "0") {
                camposExistentes[nome] = el.value;
            }
        }

        const fd = new FormData();
        fd.append("imagem", inputEl.files[0]);
        fd.append("campos_existentes", JSON.stringify(camposExistentes));

        const csrf =
            (typeof CSRF_TOKEN !== "undefined" && CSRF_TOKEN) ||
            formEl.querySelector('[name="csrfmiddlewaretoken"]')?.value ||
            "";

        btnEl.disabled = true;
        if (statusEl) statusEl.textContent = "Analisando imagem...";

        try {
            const resp = await fetch(url, {
                method: "POST",
                headers: { "X-CSRFToken": csrf },
                body: fd,
            });
            const data = await resp.json();

            if (!resp.ok || !data.ok) {
                throw new Error(data.erro || "Falha na leitura da imagem.");
            }

            const d = data.dados || {};

            if (d.meio_transporte) {
                const selMeio = getCampo("meio_transporte");
                if (selMeio) {
                    selMeio.value = d.meio_transporte;
                    selMeio.dispatchEvent(new Event("change", { bubbles: true }));
                }
            }

            preencherSeDisponivel("origem_cidade", d.origem_cidade_id);
            preencherSeDisponivel("destino_cidade", d.destino_cidade_id);
            preencherSeDisponivel("origem_aeroporto", d.origem_aeroporto_id);
            preencherSeDisponivel("destino_aeroporto", d.destino_aeroporto_id);
            preencherSeDisponivel("companhia_ou_descricao", d.companhia_ou_descricao);
            preencherSeDisponivel("data_hora_saida", d.data_hora_saida);
            preencherSeDisponivel("data_hora_chegada", d.data_hora_chegada);

            if (d.valor_passagem_unitaria !== null && d.valor_passagem_unitaria !== undefined) {
                preencherSeDisponivel("valor_passagem_unitaria", d.valor_passagem_unitaria);
            }
            if (d.taxas_extras !== null && d.taxas_extras !== undefined) {
                preencherSeDisponivel("taxas_extras", d.taxas_extras);
            }

            if (statusEl) {
                statusEl.textContent = "";
                const span = document.createElement("span");
                span.className = "text-success fw-semibold";
                span.textContent = "Campos preenchidos! Confira e salve.";
                statusEl.appendChild(span);
            }
        } catch (err) {
            console.error("[IA Deslocamento]", err);
            if (statusEl) statusEl.textContent = `Erro: ${err.message}`;
        } finally {
            btnEl.disabled = false;
        }
    });
}

function inicializarFormulariosDeslocamento() {
    const urlIa = typeof URL_EXTRAIR_DESLOCAMENTO_IA !== "undefined" ? URL_EXTRAIR_DESLOCAMENTO_IA : null;

    const modalEl = document.getElementById("modalNovoDeslocamento");
    const formModal = modalEl ? modalEl.querySelector("form") : null;
    if (formModal) {
        configurarHorarioChegada(formModal);
        configurarVisibilidadeDeslocamento(formModal, { modoModal: true });
        configurarRecalculoRota(formModal, {
            btnEl: document.getElementById("btn-recalcular-rota-modal"),
            statusEl: document.getElementById("status-rota-modal"),
        });
        if (urlIa) {
            configurarLeitorDeslocamentoIA({
                url: urlIa,
                formEl: formModal,
                inputEl: document.getElementById("input-foto-deslocamento-modal"),
                btnEl: document.getElementById("btn-ler-foto-deslocamento-modal"),
                statusEl: document.getElementById("status-ia-deslocamento-modal"),
                modalEl,
            });
        }
    }

    const formEditar = document.getElementById("form-editar-item");
    if (formEditar && formEditar.querySelector('[name="meio_transporte"]')) {
        configurarHorarioChegada(formEditar);
        configurarVisibilidadeDeslocamento(formEditar, { modoModal: false });
        configurarRecalculoRota(formEditar, {
            btnEl: document.getElementById("btn-recalcular-rota"),
            statusEl: document.getElementById("status-rota-editar"),
        });
        if (urlIa) {
            configurarLeitorDeslocamentoIA({
                url: urlIa,
                formEl: formEditar,
                inputEl: document.getElementById("input-foto-deslocamento-editar"),
                btnEl: document.getElementById("btn-ler-foto-deslocamento-editar"),
                statusEl: document.getElementById("status-ia-deslocamento-editar"),
            });
        }
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializarFormulariosDeslocamento);
} else {
    inicializarFormulariosDeslocamento();
}
