def determine_job_action(existing_hash: str | None, new_hash: str | None, trigger_present: bool) -> str:
    if not trigger_present:
        return "reverse_only" if existing_hash else "noop"
    if existing_hash == new_hash:
        return "noop"
    return "replace" if existing_hash else "create"
