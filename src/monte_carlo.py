import numpy as np

def run_weighted_monte_carlo(tickets_ponderados: list[dict], iterations: int = 10000):
    """
    Ejecuta una simulación de Monte Carlo ponderada usando los resultados del LLM.
    """
    if not tickets_ponderados:
        return {
            "p50": 0,
            "p85": 0,
            "error": "No hay tickets válidos para simular."
        }
        
    points = []
    weights = []
    
    for t in tickets_ponderados:
        sp = t.get("story_points")
        w = t.get("peso", 0)
        
        if sp is not None and w > 0:
            points.append(float(sp))
            weights.append(float(w))
            
    if not points:
        return {
            "p50": 0,
            "p85": 0,
            "error": "Los tickets válidos no tienen story points numéricos asignados o sus pesos son 0."
        }
        
    total_weight = sum(weights)
    norm_weights = [w / total_weight for w in weights]
    
    simulated_outcomes = np.random.choice(points, size=iterations, p=norm_weights)
    
    noise = np.random.lognormal(mean=0.0, sigma=0.15, size=iterations)
    simulated_outcomes_with_noise = simulated_outcomes * noise
    
    p50 = np.percentile(simulated_outcomes_with_noise, 50)
    p85 = np.percentile(simulated_outcomes_with_noise, 85)
    
    return {
        "p50": round(p50, 1),
        "p85": round(p85, 1),
        "num_referencias_usadas": len(points)
    }

def calculate_confidence(num_references: int) -> str:
    if num_references >= 5:
        return "Alto"
    elif num_references >= 2:
        return "Medio"
    else:
        return "Bajo"
