def _filter_vector_results(self, results: list, normalized_name: str, top_k: int = 3) -> list:
    if not results:
        return []

    keyword = (normalized_name or "").lower().strip()
    if not keyword:
        return results[:top_k]

    # extract alias
    aliases = [keyword]
    if "(" in keyword and ")" in keyword:
        main = keyword.split("(")[0].strip()
        alt = keyword[keyword.find("(")+1:keyword.find(")")].strip()
        if main:
            aliases.append(main)
        if alt:
            aliases.append(alt)

    aliases = list(set(aliases))

    scored = []

    for item in results:
        text = str(item.get("text", "")).lower()

        # đếm số lần xuất hiện keyword
        match_score = sum(text.count(a) for a in aliases)

        # bonus nếu source có keyword
        source = str(item.get("source", "")).lower()
        if any(a in source for a in aliases):
            match_score += 2

        if match_score > 0:
            item["match_score"] = match_score
            scored.append(item)

    # ❗ nếu không có gì match → fallback
    if not scored:
        return results[:top_k]

    # 🔥 sort theo match_score thay vì similarity
    scored = sorted(scored, key=lambda x: x["match_score"], reverse=True)

    return scored[:top_k]