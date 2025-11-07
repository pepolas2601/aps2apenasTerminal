
"""
Calculadora de Carbono (APS) — CLI
Dependências: apenas Python 3 
"""

from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple
from datetime import datetime
import json
import csv

# -------------------- FATORES DE EMISSÃO (ajustáveis) --------------------
# Unidades:
# - eletricidade: kgCO2e por kWh (média Brasil aproximada)
# - combustíveis: kgCO2e por litro (L) ou por kg/m³ conforme indicado
# - transporte: kgCO2e por passageiro-km (p.km) ou por km (veículo próprio)
EMISSION_FACTORS: Dict[str, float] = {
    # Energia / Combustíveis
    "electricity.kwh": 0.092,         # kgCO2e/kWh  (média grid BR ilustrativa)
    "gasoline.l": 2.31,               # kgCO2e/L
    "ethanol.l": 0.75,                # kgCO2e/L (valor ilustrativo com ciclo de vida)
    "diesel.l": 2.68,                 # kgCO2e/L
    "lpg.kg": 2.98,                   # kgCO2e/kg
    "ngas.m3": 1.90,                  # kgCO2e/m³ (gás natural canalizado; ilustrativo)

    # Transporte público (passageiro-km)
    "bus.pkm": 0.089,                 # kgCO2e/p.km (urbano)
    "metro_train.pkm": 0.041,         # kgCO2e/p.km

    # Voos (passageiro-km) — inclui multiplicador de efeitos em altitude moderado
    "flight.short.pkm": 0.15,         # até ~1500 km
    "flight.medium.pkm": 0.12,        # ~1500–3500 km
    "flight.long.pkm": 0.10,          # >3500 km
}

# -------------------- PREÇOS DE CRÉDITO POR TIPO DE PROJETO --------------------
# Moeda: BRL(REAL BRASILEIRO) por crédito (1 crédito = 1 tCO2e)
PROJECT_PRICES_BRL: Dict[str, float] = {
    "Reflorestamento / Aflorestamento": 75.0,
    "REDD+ (Proteção florestal)": 70.0,
    "Energia Renovável (eólica/solar)": 55.0,
    "Eficiência Energética / Indústria": 60.0,
    "Cookstoves / Social": 45.0,
}

# -------------------- MODELOS DE DADOS --------------------
@dataclass
class EmissionItem:
    categoria: str
    descricao: str
    quantidade_unidade: str
    quantidade: float
    fator_kgco2e: float
    emissoes_kgco2e: float

@dataclass
class Report:
    itens: List[EmissionItem]
    total_kgco2e: float
    total_tco2e: float
    creditos: float
    custos_por_projeto: Dict[str, float]
    criado_em: str

# -------------------- FUNÇÕES DE CÁLCULO --------------------
def kg_from_kwh(kwh: float) -> float:
    return kwh * EMISSION_FACTORS["electricity.kwh"]

def kg_from_fuel_liters(liters: float, fuel_key: str) -> float:
    return liters * EMISSION_FACTORS[fuel_key]

def kg_from_lpg(kg: float) -> float:
    return kg * EMISSION_FACTORS["lpg.kg"]

def kg_from_ngas(m3: float) -> float:
    return m3 * EMISSION_FACTORS["ngas.m3"]

def kg_from_passenger_km(pkm: float, factor_key: str) -> float:
    return pkm * EMISSION_FACTORS[factor_key]

def kg_from_car_trip(distance_km: float, km_per_liter: float, fuel_key: str) -> Tuple[float, float]:
    """
    distance_km: distância percorrida
    km_per_liter: consumo do veículo (km por litro)
    fuel_key: "gasoline.l" | "ethanol.l" | "diesel.l"
    Retorna (litros, kgCO2e)
    """
    if km_per_liter <= 0:
        raise ValueError("km/l do veículo deve ser > 0")
    liters = distance_km / km_per_liter
    kg = kg_from_fuel_liters(liters, fuel_key)
    return liters, kg

def tco2e_from_kg(kg: float) -> float:
    return kg / 1000.0

def cost_by_project(credits: float) -> Dict[str, float]:
    return {proj: round(price * credits, 2) for proj, price in PROJECT_PRICES_BRL.items()}

# -------------------- UTILITÁRIOS DE ENTRADA --------------------
def ask_float(prompt: str, default: float = 0.0) -> float:
    while True:
        try:
            raw = input(f"{prompt} [{default}]: ").strip()
            if raw == "":
                return float(default)
            value = float(raw.replace(",", "."))
            if value < 0:
                print("Valor não pode ser negativo.")
                continue
            return value
        except ValueError:
            print("Entrada inválida. Use número. Ex.: 1234.56")

def pause():
    input("\nPressione ENTER para continuar...")

# -------------------- COLETA DE DADOS --------------------
def coletar_itens() -> List[EmissionItem]:
    itens: List[EmissionItem] = []

    print("\n=== ENERGIA ELÉTRICA ===")
    kwh = ask_float("Consumo de eletricidade (kWh) no período", 0.0)
    if kwh > 0:
        kg = kg_from_kwh(kwh)
        itens.append(EmissionItem("Energia", "Eletricidade (rede BR)", "kWh", kwh,
                                  EMISSION_FACTORS["electricity.kwh"], kg))

    print("\n=== COMBUSTÍVEIS (RESIDENCIAL/EMPRESA) ===")
    gas_l = ask_float("Gasolina consumida (L)", 0.0)
    if gas_l > 0:
        kg = kg_from_fuel_liters(gas_l, "gasoline.l")
        itens.append(EmissionItem("Combustível", "Gasolina (uso geral)", "L", gas_l,
                                  EMISSION_FACTORS["gasoline.l"], kg))

    etoh_l = ask_float("Etanol consumido (L)", 0.0)
    if etoh_l > 0:
        kg = kg_from_fuel_liters(etoh_l, "ethanol.l")
        itens.append(EmissionItem("Combustível", "Etanol (uso geral)", "L", etoh_l,
                                  EMISSION_FACTORS["ethanol.l"], kg))

    diesel_l = ask_float("Diesel consumido (L)", 0.0)
    if diesel_l > 0:
        kg = kg_from_fuel_liters(diesel_l, "diesel.l")
        itens.append(EmissionItem("Combustível", "Diesel (uso geral)", "L", diesel_l,
                                  EMISSION_FACTORS["diesel.l"], kg))

    lpg_kg = ask_float("GLP (gás de cozinha) consumido (kg)", 0.0)
    if lpg_kg > 0:
        kg = kg_from_lpg(lpg_kg)
        itens.append(EmissionItem("Combustível", "GLP (kg)", "kg", lpg_kg,
                                  EMISSION_FACTORS["lpg.kg"], kg))

    ngas_m3 = ask_float("Gás Natural (m³)", 0.0)
    if ngas_m3 > 0:
        kg = kg_from_ngas(ngas_m3)
        itens.append(EmissionItem("Combustível", "Gás Natural (m³)", "m³", ngas_m3,
                                  EMISSION_FACTORS["ngas.m3"], kg))

    print("\n=== TRANSPORTE — VEÍCULO PRÓPRIO ===")
    dist_km = ask_float("Distância total percorrida (km)", 0.0)
    if dist_km > 0:
        consumo = ask_float("Consumo do veículo (km por litro)", 12.0)
        print("Combustível do veículo: [1] Gasolina  [2] Etanol  [3] Diesel")
        op = input("Escolha 1/2/3 [1]: ").strip() or "1"
        fuel_key = {"1": "gasoline.l", "2": "ethanol.l", "3": "diesel.l"}.get(op, "gasoline.l")
        litros, kg = kg_from_car_trip(dist_km, consumo, fuel_key)
        itens.append(EmissionItem("Transporte (carro)",
                                  f"Carro ({'gasolina' if fuel_key=='gasoline.l' else 'etanol' if fuel_key=='ethanol.l' else 'diesel'})",
                                  "km", dist_km, EMISSION_FACTORS[fuel_key] / max(consumo, 1e-9) * 1.0,
                                  kg))

    print("\n=== TRANSPORTE — PÚBLICO (passageiro-km) ===")
    bus_pkm = ask_float("Ônibus urbano/intermunicipal (p.km)", 0.0)
    if bus_pkm > 0:
        kg = kg_from_passenger_km(bus_pkm, "bus.pkm")
        itens.append(EmissionItem("Transporte público", "Ônibus (p.km)", "p.km", bus_pkm,
                                  EMISSION_FACTORS["bus.pkm"], kg))

    rail_pkm = ask_float("Metrô/Trem (p.km)", 0.0)
    if rail_pkm > 0:
        kg = kg_from_passenger_km(rail_pkm, "metro_train.pkm")
        itens.append(EmissionItem("Transporte público", "Metrô/Trem (p.km)", "p.km", rail_pkm,
                                  EMISSION_FACTORS["metro_train.pkm"], kg))

    print("\n=== VOOS — informe p.km por faixa (ex.: 1000 km de voo curto) ===")
    f_short = ask_float("Voos CURTOS (p.km) — até ~1500 km", 0.0)
    if f_short > 0:
        kg = kg_from_passenger_km(f_short, "flight.short.pkm")
        itens.append(EmissionItem("Voos", "Curto curso (p.km)", "p.km", f_short,
                                  EMISSION_FACTORS["flight.short.pkm"], kg))

    f_med = ask_float("Voos MÉDIOS (p.km) — ~1500–3500 km", 0.0)
    if f_med > 0:
        kg = kg_from_passenger_km(f_med, "flight.medium.pkm")
        itens.append(EmissionItem("Voos", "Médio curso (p.km)", "p.km", f_med,
                                  EMISSION_FACTORS["flight.medium.pkm"], kg))

    f_long = ask_float("Voos LONGOS (p.km) — >3500 km", 0.0)
    if f_long > 0:
        kg = kg_from_passenger_km(f_long, "flight.long.pkm")
        itens.append(EmissionItem("Voos", "Longo curso (p.km)", "p.km", f_long,
                                  EMISSION_FACTORS["flight.long.pkm"], kg))

    return itens

# -------------------- RELATÓRIO --------------------
def gerar_relatorio(itens: List[EmissionItem]) -> Report:
    total_kg = sum(i.emissoes_kgco2e for i in itens)
    total_t = tco2e_from_kg(total_kg)
    creditos = total_t                       # 1 crédito = 1 tCO2e
    custos = cost_by_project(creditos)
    return Report(
        itens=itens,
        total_kgco2e=round(total_kg, 3),
        total_tco2e=round(total_t, 4),
        creditos=round(creditos, 4),
        custos_por_projeto={k: round(v, 2) for k, v in custos.items()},
        criado_em=datetime.now().isoformat(timespec="seconds"),
    )

def imprimir_relatorio(rep: Report) -> None:
    print("\n" + "=" * 70)
    print("RELATÓRIO DE EMISSÕES E COMPENSAÇÃO (APS)".center(70))
    print("=" * 70)
    for it in rep.itens:
        print(f"[{it.categoria}] {it.descricao}: {it.quantidade:.3f} {it.quantidade_unidade}  | "
              f"Fator={it.fator_kgco2e:.4f} kgCO2e/unid  ->  Emissões={it.emissoes_kgco2e:.3f} kgCO2e")
    print("-" * 70)
    print(f"TOTAL: {rep.total_kgco2e:.3f} kgCO2e  |  {rep.total_tco2e:.4f} tCO2e")
    print(f"CRÉDITOS NECESSÁRIOS: {rep.creditos:.4f} (1 crédito = 1 tCO2e)")
    print("\nCUSTO ESTIMADO POR TIPO DE PROJETO (BRL):")
    for nome, custo in rep.custos_por_projeto.items():
        print(f" - {nome}: R$ {custo:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    melhor = min(rep.custos_por_projeto.items(), key=lambda kv: kv[1])
    print("\nOpção de menor custo (estimativa): "
          f"{melhor[0]} -> R$ {melhor[1]:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    print("=" * 70)

def salvar_json(rep: Report, caminho: str) -> None:
    payload = {
        "meta": {"versao": "1.0", "criado_em": rep.criado_em},
        "itens": [asdict(i) for i in rep.itens],
        "totais": {
            "kgco2e": rep.total_kgco2e,
            "tco2e": rep.total_tco2e,
            "creditos": rep.creditos,
        },
        "custos_brl": rep.custos_por_projeto,
        "observacao": "Fatores de emissão ilustrativos. Ajuste conforme sua pesquisa/metodologia."
    }
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Arquivo salvo: {caminho}")

def salvar_csv(rep: Report, caminho: str) -> None:
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["categoria", "descricao", "quantidade", "unidade", "fator_kgco2e", "emissoes_kgco2e"])
        for it in rep.itens:
            w.writerow([it.categoria, it.descricao, it.quantidade, it.quantidade_unidade,
                        round(it.fator_kgco2e, 6), round(it.emissoes_kgco2e, 6)])
        w.writerow([])
        w.writerow(["TOTAL_kgCO2e", rep.total_kgco2e])
        w.writerow(["TOTAL_tCO2e", rep.total_tco2e])
        w.writerow(["CREDITOS", rep.creditos])
        w.writerow([])
        w.writerow(["CUSTOS_BRL (1 crédito = 1 tCO2e)"])
        for nome, custo in rep.custos_por_projeto.items():
            w.writerow([nome, custo])
    print(f"Arquivo salvo: {caminho}")

# -------------------- INTERFACE DE LINHA DE COMANDO --------------------
def main():
    print("\n=== CALCULADORA DE CARBONO — APS ===")
    print("Preencha os dados do período (mensal, anual, projeto — você decide).")

    itens = coletar_itens()
    if not itens:
        print("\nNenhum dado informado. Encerrando.")
        return

    rep = gerar_relatorio(itens)
    imprimir_relatorio(rep)

    while True:
        print("\nDeseja salvar o relatório?")
        print("[1] JSON   [2] CSV   [3] Ambos   [ENTER] Não salvar")
        opt = input("Escolha: ").strip()
        if opt == "":
            break
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if opt == "1":
            salvar_json(rep, f"relatorio_carbono_{stamp}.json")
            break
        elif opt == "2":
            salvar_csv(rep, f"relatorio_carbono_{stamp}.csv")
            break
        elif opt == "3":
            salvar_json(rep, f"relatorio_carbono_{stamp}.json")
            salvar_csv(rep, f"relatorio_carbono_{stamp}.csv")
            break
        else:
            print("Opção inválida.")

    print("\nConcluído. Obrigado por usar a Calculadora de Carbono!")

if __name__ == "__main__":
    main()