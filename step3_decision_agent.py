"""
Türkiye Ekonomisi Asistanı — MVP Adım 3: Karar & Aksiyon Öneri Ajanı
====================================================================
- Adım 2'nin ekonometrik ve stres testi çıktılarını (econometric_stress_results.json)
  ve Adım 1 özetini (pipeline_summary.json) okur.
- 5 düğümlü ajan iş akışı (LangGraph StateGraph varsa onu, yoksa eşdeğer
  yerleşik durum makinesini) çalıştırır:
    1) risk_diagnostics_node  -> Eşik ihlallerini ve baskın risk kanalını teşhis eder.
    2) lever_quantifier_node  -> Fiyatlama, DSO, stok/tedarik ve FX hedge kaldıraçlarının
                                 Milyon TL bazlı etkisini hesaplar.
    3) action_planner_node    -> CFO, Satış ve Tedarik Zinciri için 30-60-90 günlük
                                 öncelikli aksiyon planını oluşturur.
    4) executive_brief_node   -> Yapılandırılmış yönetici özeti üretir.
    5) llm_commentary_node    -> GEMINI_API_KEY tanımlıysa Gemini API üzerinden canlı
                                 CFO doğal dil değerlendirmesi üretir; değilse
                                 yapılandırılmış Türkçe yönetici yorumu oluşturur.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, TypedDict

try:
    from langgraph.graph import END, StateGraph  # type: ignore
    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False

BASE_DIR = Path(__file__).resolve().parent
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
STRESS_JSON = DATA_PROCESSED_DIR / "econometric_stress_results.json"
SUMMARY_JSON = DATA_PROCESSED_DIR / "pipeline_summary.json"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class AgentState(TypedDict, total=False):
    pipeline_summary: Dict[str, Any]
    stress_results: Dict[str, Any]
    diagnostics: List[Dict[str, Any]]
    mitigation_levers: Dict[str, List[Dict[str, Any]]]
    action_plan_30_60_90: List[Dict[str, Any]]
    executive_summary_text: str
    cfo_commentary: str
    cfo_commentary_mode: str
    orchestrator: str


def risk_diagnostics_node(state: AgentState) -> AgentState:
    scenarios = state["stress_results"]["stress_test_scenarios"]
    base = next(s for s in scenarios if s["scenario_id"] == "baseline")
    diagnostics: List[Dict[str, Any]] = []

    for s in scenarios:
        breaches: List[str] = []
        if s["monthly_financing_cost_mn_try"] > s["monthly_ebitda_mn_try"]:
            gap = round(s["monthly_financing_cost_mn_try"] - s["monthly_ebitda_mn_try"], 2)
            breaches.append(f"Finansman maliyeti FAVÖK'ü aşıyor (+{gap:.2f} M TL/ay açık)")
        if s["gross_margin_pct"] < 22.0:
            breaches.append(f"Brüt kâr marjı %22 eşiğinin altında (%{s['gross_margin_pct']:.1f})")
        if s["dso_days"] >= 100.0:
            breaches.append(f"Tahsilat vadesi (DSO) 100 gün kritik sınırında/üzerinde ({s['dso_days']:.1f} gün)")
        if s["monthly_ocf_mn_try"] < -15.0:
            breaches.append(f"Şiddetli nakit çıkışı ({s['monthly_ocf_mn_try']:.2f} M TL/ay)")
        elif s["monthly_ocf_mn_try"] < 0:
            breaches.append(f"Negatif işletme nakit akışı ({s['monthly_ocf_mn_try']:.2f} M TL/ay)")

        if s["monthly_ocf_mn_try"] <= -45.0 or len(breaches) >= 4:
            severity = "KRİTİK"
        elif s["monthly_ocf_mn_try"] <= -20.0 or len(breaches) >= 3:
            severity = "YÜKSEK"
        elif len(breaches) >= 1:
            severity = "ORTA"
        else:
            severity = "DÜŞÜK"

        gm_drop = round(base["gross_margin_pct"] - s["gross_margin_pct"], 2)
        dso_jump = round(s["dso_days"] - base["dso_days"], 1)
        if gm_drop >= 2.0 and dso_jump >= 5.0:
            dominant_channel = "Bileşik Marj Daralması + DSO/Finansman Sıkışması"
        elif gm_drop >= 2.0:
            dominant_channel = "İthal Hammadde Kur Şoku & Sözleşme Fiyat Katılığı"
        elif dso_jump >= 4.0:
            dominant_channel = "Tahsilat Vadesi (DSO) Uzaması & Ticari Kredi Maliyeti"
        else:
            dominant_channel = "Yapısal İşletme Sermayesi Finansman Yükü"

        diagnostics.append({
            "scenario_id": s["scenario_id"],
            "scenario_name": s["scenario_name"],
            "severity": severity,
            "dominant_channel": dominant_channel,
            "gm_drop_pp": gm_drop,
            "dso_jump_days": dso_jump,
            "ocf_mn_try": s["monthly_ocf_mn_try"],
            "ebitda_mn_try": s["monthly_ebitda_mn_try"],
            "financing_cost_mn_try": s["monthly_financing_cost_mn_try"],
            "breaches": breaches,
        })

    return {**state, "diagnostics": diagnostics}


def lever_quantifier_node(state: AgentState) -> AgentState:
    scenarios = state["stress_results"]["stress_test_scenarios"]
    latest = state["pipeline_summary"]["latest_month_snapshot"]
    base_loan_rate_annual = latest.get("policy_rate_pct", 35.0) + 8.5

    levers_by_scenario: Dict[str, List[Dict[str, Any]]] = {}

    for s in scenarios:
        rev = s["monthly_revenue_mn_try"]
        cogs = s["monthly_cogs_mn_try"]
        rate_annual = base_loan_rate_annual + (10.0 if "rate" in s["scenario_id"] or "combined" in s["scenario_id"] else 0.0)
        monthly_rate = (rate_annual / 100.0) / 12.0

        pricing_ebitda_gain = round(rev * 0.020, 2)
        nwc_release_dso = round((rev / 30.0) * 15.0, 2)
        fin_saving_dso = round(nwc_release_dso * 0.55 * monthly_rate, 2)
        monthly_ocf_gain_dso = round(nwc_release_dso / 3.0 + fin_saving_dso, 2)

        nwc_release_sc = round((cogs / 30.0) * 12.0, 2)
        fin_saving_sc = round(nwc_release_sc * 0.55 * monthly_rate, 2)
        monthly_ocf_gain_sc = round(nwc_release_sc / 3.0 + fin_saving_sc, 2)

        is_fx_shock = "fx" in s["scenario_id"] or "combined" in s["scenario_id"]
        hedge_ebitda_gain = round(cogs * 0.72 * 0.50 * 0.06, 2) if is_fx_shock else round(cogs * 0.72 * 0.50 * 0.015, 2)

        levers_by_scenario[s["scenario_id"]] = [
            {
                "lever": "Sözleşme Kur Geçişkenliği Revizyonu (Haftalık/Döviz Endeksli Fiyatlama)",
                "owner": "Satış Direktörü & CFO",
                "target_metric": "Brüt Marj +2,0 puan",
                "monthly_ebitda_impact_mn_try": pricing_ebitda_gain,
                "nwc_release_mn_try": 0.0,
                "monthly_cash_impact_mn_try": pricing_ebitda_gain,
            },
            {
                "lever": "DSO Optimizasyonu (-15 Gün: DBS, Erken Ödeme İskontosu, Kredi Limiti)",
                "owner": "CFO & Finans Müdürü",
                "target_metric": f"DSO {s['dso_days']:.1f} -> {max(s['dso_days'] - 15.0, 60.0):.1f} gün",
                "monthly_ebitda_impact_mn_try": 0.0,
                "nwc_release_mn_try": nwc_release_dso,
                "monthly_cash_impact_mn_try": monthly_ocf_gain_dso,
            },
            {
                "lever": "Tedarik Zinciri & Stok Optimizasyonu (+7 Gün DPO / -5 Gün DIO)",
                "owner": "Tedarik Zinciri & Satın Alma",
                "target_metric": "CCC -12 gün",
                "monthly_ebitda_impact_mn_try": 0.0,
                "nwc_release_mn_try": nwc_release_sc,
                "monthly_cash_impact_mn_try": monthly_ocf_gain_sc,
            },
            {
                "lever": "İthal Hammadde FX Hedge Programı (%50 Forward / Opsiyon)",
                "owner": "Hazine & CFO",
                "target_metric": "Kur şoku COGS oynaklığında %50 koruma",
                "monthly_ebitda_impact_mn_try": hedge_ebitda_gain,
                "nwc_release_mn_try": 0.0,
                "monthly_cash_impact_mn_try": hedge_ebitda_gain,
            },
        ]

    return {**state, "mitigation_levers": levers_by_scenario}


def action_planner_node(state: AgentState) -> AgentState:
    combined_levers = state["mitigation_levers"]["scenario_c_combined_stress"]
    p_gain = combined_levers[0]["monthly_cash_impact_mn_try"]
    dso_nwc = combined_levers[1]["nwc_release_mn_try"]
    dso_cash = combined_levers[1]["monthly_cash_impact_mn_try"]
    sc_nwc = combined_levers[2]["nwc_release_mn_try"]
    hedge_gain = combined_levers[3]["monthly_cash_impact_mn_try"]

    plan = [
        {
            "horizon": "0-30 Gün (Acil Koruma)",
            "priority": "P1",
            "owner": "Satış Direktörü & CFO",
            "action": "B2B kimya çerçeve sözleşmelerinde fiyat revizyon periyodunu 30 günden 7-14 güne çek; USD/EUR sepet (%60/%40) eskalasyon maddesi ekle.",
            "expected_impact": f"Kombine streste aylık +{p_gain:.2f} M TL FAVÖK ve nakit koruması.",
        },
        {
            "horizon": "0-30 Gün (Acil Koruma)",
            "priority": "P1",
            "owner": "CFO & Finans",
            "action": "DSO'su 100 günü aşan müşteri segmentini DBS (Doğrudan Borçlandırma Sistemi) ve %2-3 peşin ödeme iskontosu programına geçir.",
            "expected_impact": f"15 günlük DSO düşüşüyle {dso_nwc:.1f} M TL işletme sermayesi serbest bırakma (aylık +{dso_cash:.2f} M TL nakit iyileşmesi).",
        },
        {
            "horizon": "31-60 Gün (Yapısal Dengeleme)",
            "priority": "P2",
            "owner": "Hazine & CFO",
            "action": "İthal hammadde (COGS'un %72'si) için 90 günlük dönen %50 FX forward/opsiyon hedge mekanizması kur; TL kısa vadeli kredi payını azalt.",
            "expected_impact": f"Kur şoku senaryosunda aylık +{hedge_gain:.2f} M TL marj tamponu.",
        },
        {
            "horizon": "61-90 Gün (Operasyonel Verimlilik)",
            "priority": "P2",
            "owner": "Tedarik Zinciri & Satın Alma",
            "action": "Ana Avrupa/Asya kimya tedarikçileriyle tedarikçi finansmanı (DPO +7 gün) ve ABC bazlı stok sınıflandırması (DIO -5 gün) uygula.",
            "expected_impact": f"CCC'de 12 gün iyileşme ve {sc_nwc:.1f} M TL ilave nakit serbestisi.",
        },
    ]
    return {**state, "action_plan_30_60_90": plan}


def executive_brief_node(state: AgentState) -> AgentState:
    diags = {d["scenario_id"]: d for d in state["diagnostics"]}
    base = diags["baseline"]
    comb = diags["scenario_c_combined_stress"]
    comb_levers = state["mitigation_levers"]["scenario_c_combined_stress"]
    total_monthly_mitigation = round(sum(l["monthly_cash_impact_mn_try"] for l in comb_levers), 2)
    post_mitigation_ocf = round(comb["ocf_mn_try"] + total_monthly_mitigation, 2)

    summary = (
        f"Baz senaryoda aylık {base['ebitda_mn_try']:.2f} M TL FAVÖK üretilmesine karşın "
        f"{base['financing_cost_mn_try']:.2f} M TL tutarındaki işletme sermayesi finansman maliyeti "
        f"nakit akışını hafif negatifte ({base['ocf_mn_try']:.2f} M TL/ay) tutmaktadır. "
        f"Kombine stres senaryosunda (Kur +%20 & Faiz +10 puan) aylık işletme nakit açığı "
        f"{comb['ocf_mn_try']:.2f} M TL seviyesine derinleşmektedir. "
        f"Önerilen 4 aksiyon kaldıracı birlikte devreye alındığında aylık toplam +{total_monthly_mitigation:.2f} M TL "
        f"nakit iyileşmesi sağlanarak kombine stres altındaki aylık nakit akışı {post_mitigation_ocf:+.2f} M TL "
        f"seviyesine taşınabilmektedir."
    )
    return {**state, "executive_summary_text": summary}


def _call_gemini_cfo_commentary(api_key: str, model: str, prompt: str) -> str:
    """
    Harici SDK gerektirmeden hem Google AI Studio hem de Vertex AI Express Mode
    API anahtarlarıyla (x-goog-api-key header) canlı CFO doğal dil yorumu üretir.
    """
    urls = [
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:generateContent",
    ]

    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1200},
    }).encode("utf-8")

    errors: List[str] = []
    for url in urls:
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if not candidates:
                raise ValueError("Gemini API boş yanıt döndürdü.")
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                return text
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="ignore")[:220]
            except Exception:
                pass
            errors.append(f"{url.split('/')[2]} -> HTTP {exc.code}: {err_body}")
        except Exception as exc:
            errors.append(f"{url.split('/')[2]} -> {exc}")

    raise ValueError(" | ".join(errors))


def llm_commentary_node(state: AgentState) -> AgentState:
    """GEMINI_API_KEY varsa canlı Gemini CFO değerlendirmesi, yoksa deterministik yönetici yorumu üretir."""
    _load_dotenv(BASE_DIR / ".env")
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    diags = {d["scenario_id"]: d for d in state["diagnostics"]}
    base = diags["baseline"]
    fx_s = diags["scenario_a_fx_shock"]
    rate_s = diags["scenario_b_rate_tightening"]
    comb = diags["scenario_c_combined_stress"]
    src = state["pipeline_summary"].get("company_data_source", "synthetic_b2b_chemistry")

    prompt = (
        "Sen Türkiye'de faaliyet gösteren orta-büyük ölçekli bir B2B endüstriyel kimya şirketinin "
        "deneyimli CFO danışmanısın. Aşağıdaki canlı TCMB EVDS 3 tabanlı stres testi çıktılarına dayanarak "
        "Yönetim Kurulu için en fazla 3 kısa paragraftan oluşan, doğrudan aksiyon odaklı ve rakamlara sadık "
        "Türkçe bir yönetici değerlendirmesi yaz (başlık kullanma, giriş cümlesi/selamlama yazma):\n\n"
        f"- Şirket Veri Kaynağı: {src}\n"
        f"- Yönetici Özeti: {state['executive_summary_text']}\n"
        f"- Senaryo A (Kur +%20): Nakit Akışı {fx_s['ocf_mn_try']:.2f} M TL/ay, Marj düşüşü {fx_s['gm_drop_pp']:.2f} puan\n"
        f"- Senaryo B (Faiz +10 puan): Nakit Akışı {rate_s['ocf_mn_try']:.2f} M TL/ay, DSO artışı +{rate_s['dso_jump_days']:.1f} gün\n"
        f"- Senaryo C (Kombine Stres): Nakit Akışı {comb['ocf_mn_try']:.2f} M TL/ay, FAVÖK {comb['ebitda_mn_try']:.2f} M TL, Finansman Maliyeti {comb['financing_cost_mn_try']:.2f} M TL\n"
    )

    if api_key:
        for candidate_model in dict.fromkeys([model, "gemini-3.5-flash-lite", "gemini-flash-latest"]):
            try:
                text = _call_gemini_cfo_commentary(api_key, candidate_model, prompt)
                if text:
                    return {**state, "cfo_commentary": text, "cfo_commentary_mode": f"gemini_live:{candidate_model}"}
            except (urllib.error.URLError, ValueError, KeyError, TimeoutError) as exc:
                print(f"[Bilgi] Canlı LLM çağrısı ({candidate_model}) başarısız: {exc}")

    fallback = (
        f"Mevcut finansal yapı ({src}) incelendiğinde şirketin operasyonel kârlılığı baz senaryoda aylık "
        f"{base['ebitda_mn_try']:.2f} M TL FAVÖK üretebilmekte, ancak {base['financing_cost_mn_try']:.2f} M TL "
        f"seviyesindeki işletme sermayesi finansman yükü nedeniyle serbest nakit yaratımı sınırlı kalmaktadır. "
        f"Özellikle %{abs(fx_s['gm_drop_pp']):.1f} puanlık brüt marj daralmasına yol açan ani kur şokları ile "
        f"DSO'yu +{rate_s['dso_jump_days']:.1f} gün uzatan faiz sıkılaşması birleştiğinde, bilançodaki asıl kırılganlık "
        f"kârlılıktan ziyade işletme sermayesi nakit açığı ({comb['ocf_mn_try']:.2f} M TL/ay) kanalından gelmektedir. "
        f"Bu nedenle Yönetim Kurulu gündemindeki ilk iki öncelik, yeni kredi limiti aramak yerine çerçeve satış "
        f"sözleşmelerinde 7–14 günlük döviz eskalasyonuna geçmek ve 100 gün üstü alacakları DBS ile 15 gün "
        f"kısaltarak işletme sermayesini iç kaynakla fonlamak olmalıdır."
    )
    return {**state, "cfo_commentary": fallback, "cfo_commentary_mode": "deterministic_cfo_fallback"}


def build_and_run_agent() -> AgentState:
    if not STRESS_JSON.exists() or not SUMMARY_JSON.exists():
        raise FileNotFoundError("Önce step1_data_pipeline.py ve step2_econometric_engine.py çalıştırılmalıdır.")

    initial_state: AgentState = {
        "pipeline_summary": json.loads(SUMMARY_JSON.read_text(encoding="utf-8")),
        "stress_results": json.loads(STRESS_JSON.read_text(encoding="utf-8")),
    }

    if HAS_LANGGRAPH:
        graph = StateGraph(AgentState)
        graph.add_node("risk_diagnostics", risk_diagnostics_node)
        graph.add_node("lever_quantifier", lever_quantifier_node)
        graph.add_node("action_planner", action_planner_node)
        graph.add_node("executive_brief", executive_brief_node)
        graph.add_node("llm_commentary", llm_commentary_node)

        graph.set_entry_point("risk_diagnostics")
        graph.add_edge("risk_diagnostics", "lever_quantifier")
        graph.add_edge("lever_quantifier", "action_planner")
        graph.add_edge("action_planner", "executive_brief")
        graph.add_edge("executive_brief", "llm_commentary")
        graph.add_edge("llm_commentary", END)

        app = graph.compile()
        final_state: AgentState = app.invoke(initial_state)
        final_state["orchestrator"] = "langgraph_stategraph"
    else:
        state = risk_diagnostics_node(initial_state)
        state = lever_quantifier_node(state)
        state = action_planner_node(state)
        state = executive_brief_node(state)
        final_state = llm_commentary_node(state)
        final_state["orchestrator"] = "builtin_state_machine"

    report_payload = {
        "orchestrator": final_state["orchestrator"],
        "cfo_commentary_mode": final_state["cfo_commentary_mode"],
        "executive_summary": final_state["executive_summary_text"],
        "cfo_commentary": final_state["cfo_commentary"],
        "diagnostics": final_state["diagnostics"],
        "mitigation_levers": final_state["mitigation_levers"],
        "action_plan_30_60_90": final_state["action_plan_30_60_90"],
    }
    json_out = DATA_PROCESSED_DIR / "decision_agent_report.json"
    md_out = DATA_PROCESSED_DIR / "yonetici_karar_raporu.md"

    json_out.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [
        "# Türkiye Ekonomisi Asistanı — Yönetici Karar & Aksiyon Raporu",
        "",
        f"**Makro Mod:** `{initial_state['pipeline_summary']['data_mode']}` | "
        f"**Şirket Verisi:** `{initial_state['pipeline_summary'].get('company_data_source', 'synthetic')}` | "
        f"**Yorum Motoru:** `{final_state['cfo_commentary_mode']}`",
        "",
        "## Yönetici Özeti",
        final_state["executive_summary_text"],
        "",
        "## CFO Doğal Dil Değerlendirmesi",
        final_state["cfo_commentary"],
        "",
        "## Senaryo Risk Teşhisi",
        "| Senaryo | Risk Seviyesi | Baskın Risk Kanalı | Aylık Nakit Akışı (M TL) |",
        "| :--- | :---: | :--- | :---: |",
    ]
    for d in final_state["diagnostics"]:
        md_lines.append(
            f"| {d['scenario_name']} | **{d['severity']}** | {d['dominant_channel']} | {d['ocf_mn_try']:.2f} |"
        )

    md_lines.extend([
        "",
        "## 30-60-90 Gün Öncelikli Aksiyon Planı",
        "| Dönem | Öncelik | Sorumlu | Aksiyon | Beklenen Etki |",
        "| :--- | :---: | :--- | :--- | :--- |",
    ])
    for item in final_state["action_plan_30_60_90"]:
        md_lines.append(
            f"| {item['horizon']} | {item['priority']} | {item['owner']} | {item['action']} | {item['expected_impact']} |"
        )

    md_out.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return final_state


if __name__ == "__main__":
    out = build_and_run_agent()
    print("=== Türkiye Ekonomisi Asistanı | Adım 3 Karar Ajanı Tamamlandı ===")
    print(f"Orkestratör  : {out['orchestrator']}")
    print(f"Yorum Motoru : {out['cfo_commentary_mode']}")
    print(f"\nCFO Değerlendirmesi:\n{out['cfo_commentary']}\n")
    print(f"Çıktılar: {DATA_PROCESSED_DIR / 'decision_agent_report.json'}")
    print(f"          {DATA_PROCESSED_DIR / 'yonetici_karar_raporu.md'}")
