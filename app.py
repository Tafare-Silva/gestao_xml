"""
Interface web com Streamlit para classificação de NF-e / NFC-e por UF.
Execute com: streamlit run app.py
"""
import io
import zipfile
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from processor.file_handler import process_zip_to_zips

st.set_page_config(
    page_title="Classificador NF-e / NFC-e",
    page_icon="📄",
    layout="wide",
)

st.title("📄 Classificador NF-e / NFC-e por UF")
st.markdown(
    "Faça upload de um ou mais arquivos **ZIP** contendo XMLs de NF-e ou NFC-e. "
    "A aplicação separa as notas em **intraestadual** e **interestadual** e exibe estatísticas."
)

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Configurações")
    home_uf = st.selectbox(
        "Estado do emitente (seu estado)",
        options=[
            "PR", "SP", "MG", "RJ", "RS", "SC", "BA", "GO", "ES", "PE",
            "CE", "MT", "MS", "PA", "MA", "RN", "AL", "PB", "PI", "RO",
            "AM", "TO", "AC", "AP", "RR", "SE", "DF",
        ],
        index=0,
    )
    output_mode = st.radio(
        "Formato de saída",
        ["ZIPs separados por categoria", "ZIP único com subpastas"],
    )
    st.markdown("---")
    st.caption("NFC-e sem endereço de destino são classificadas como **intraestadual**.")

# ── Upload ─────────────────────────────────────────────────────────────────────
uploaded_files = st.file_uploader(
    "Selecione os ZIPs para processar",
    type=["zip"],
    accept_multiple_files=True,
)

if not uploaded_files:
    st.info("Aguardando upload de arquivos ZIP...")
    st.stop()

if st.button("▶️ Processar", type="primary", use_container_width=True):
    for uploaded in uploaded_files:
        st.markdown(f"### `{uploaded.name}`")

        progress_bar = st.progress(0, text="Lendo arquivo...")
        log_area = st.empty()
        logs: list[str] = []
        counter = [0]

        def on_progress(msg: str):
            logs.append(msg)
            counter[0] += 1
            if counter[0] % 50 == 0:
                log_area.caption(f"Processados: {counter[0]} arquivos — {msg[:80]}")

        with st.spinner("Classificando XMLs..."):
            zip_bytes = uploaded.read()
            try:
                zips_out, result = process_zip_to_zips(zip_bytes, home_uf, on_progress)
            except zipfile.BadZipFile:
                st.error(f"❌ `{uploaded.name}` não é um ZIP válido.")
                progress_bar.empty()
                log_area.empty()
                continue

        progress_bar.empty()
        log_area.empty()

        # ── Métricas principais ────────────────────────────────────────────────
        st.markdown("#### Resumo")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total de XMLs", f"{result.total:,}")
        c2.metric("Intraestadual", f"{result.intraestadual:,}",
                  f"{result.intraestadual/result.total*100:.1f}%" if result.total else "—")
        c3.metric("Interestadual", f"{result.interestadual:,}",
                  f"{result.interestadual/result.total*100:.1f}%" if result.total else "—")
        c4.metric("Indefinido", f"{result.indefinido:,}")

        # ── Gráficos ──────────────────────────────────────────────────────────
        st.markdown("#### Estatísticas")
        gcol1, gcol2 = st.columns(2)

        # Gráfico 1 — Distribuição intra / inter / indefinido (donut)
        with gcol1:
            labels = ["Intraestadual", "Interestadual", "Indefinido"]
            values = [result.intraestadual, result.interestadual, result.indefinido]
            colors = ["#2196F3", "#FF9800", "#9E9E9E"]
            fig_donut = go.Figure(go.Pie(
                labels=labels,
                values=values,
                hole=0.55,
                marker_colors=colors,
                textinfo="label+percent",
                hovertemplate="%{label}: %{value:,} notas<extra></extra>",
            ))
            fig_donut.update_layout(
                title="Distribuição por destino",
                showlegend=False,
                height=320,
                margin=dict(t=50, b=10, l=10, r=10),
            )
            st.plotly_chart(fig_donut, width="stretch")

        # Gráfico 2 — Distribuição por modelo (NF-e vs NFC-e)
        with gcol2:
            if result.por_modelo:
                modelos = list(result.por_modelo.keys())
                qtds = list(result.por_modelo.values())
                fig_modelo = px.bar(
                    x=modelos, y=qtds,
                    labels={"x": "Modelo", "y": "Quantidade"},
                    title="Notas por tipo de documento",
                    color=modelos,
                    color_discrete_sequence=["#4CAF50", "#9C27B0"],
                    text=qtds,
                )
                fig_modelo.update_traces(texttemplate="%{text:,}", textposition="outside")
                fig_modelo.update_layout(
                    showlegend=False, height=320,
                    margin=dict(t=50, b=10, l=10, r=10),
                    yaxis_title="Quantidade",
                )
                st.plotly_chart(fig_modelo, width="stretch")
            else:
                st.info("Sem dados de modelo de documento.")

        # Gráfico 3 — Top UFs de destino interestaduais (barra horizontal)
        if result.dest_ufs:
            st.markdown("#### Estados de destino (notas interestaduais)")
            sorted_ufs = sorted(result.dest_ufs.items(), key=lambda x: x[1], reverse=True)
            ufs   = [u for u, _ in sorted_ufs]
            qtds  = [q for _, q in sorted_ufs]
            pcts  = [f"{q/result.interestadual*100:.1f}%" for q in qtds]

            fig_ufs = px.bar(
                x=qtds, y=ufs,
                orientation="h",
                labels={"x": "Quantidade de notas", "y": "UF"},
                title=f"Distribuição por estado de destino ({len(ufs)} estados)",
                text=[f"{q:,}  ({p})" for q, p in zip(qtds, pcts)],
                color=qtds,
                color_continuous_scale="Blues",
            )
            fig_ufs.update_traces(textposition="outside")
            fig_ufs.update_layout(
                yaxis=dict(autorange="reversed"),
                coloraxis_showscale=False,
                height=max(300, len(ufs) * 32 + 80),
                margin=dict(t=50, b=10, l=60, r=120),
            )
            st.plotly_chart(fig_ufs, width="stretch")

        # ── Downloads ──────────────────────────────────────────────────────────
        st.markdown("#### Download dos arquivos classificados")
        stem = Path(uploaded.name).stem

        if output_mode == "ZIPs separados por categoria":
            cols = st.columns(3)
            entries = [
                ("intraestadual", f"⬇️ Intraestadual ({result.intraestadual:,})", cols[0]),
                ("interestadual", f"⬇️ Interestadual ({result.interestadual:,})", cols[1]),
                ("indefinido",    f"⬇️ Indefinido ({result.indefinido:,})",        cols[2]),
            ]
            for cat, label, col in entries:
                count = getattr(result, cat)
                col.download_button(
                    label=label,
                    data=zips_out[cat],
                    file_name=f"{stem}_{cat}.zip",
                    mime="application/zip",
                    disabled=(count == 0),
                    use_container_width=True,
                )
        else:
            combined_buf = io.BytesIO()
            with zipfile.ZipFile(combined_buf, "w", zipfile.ZIP_DEFLATED) as out_zf:
                for cat in ("intraestadual", "interestadual", "indefinido"):
                    with zipfile.ZipFile(io.BytesIO(zips_out[cat])) as cat_zf:
                        for item in cat_zf.infolist():
                            out_zf.writestr(f"{cat}/{item.filename}", cat_zf.read(item.filename))

            st.download_button(
                label=f"⬇️ Baixar ZIP unificado ({result.total:,} notas)",
                data=combined_buf.getvalue(),
                file_name=f"{stem}_classificado.zip",
                mime="application/zip",
                use_container_width=True,
            )

        st.markdown("---")
