def safe_rate(completed: int, total: int) -> float:
    total_i = int(total or 0)
    completed_i = int(completed or 0)
    if total_i <= 0:
        return 0.0
    return round((completed_i / total_i) * 100.0, 2)
