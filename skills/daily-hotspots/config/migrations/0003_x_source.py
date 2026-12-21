def migrate(tree, ctx):
    sources = tree.get("config/watchlist.json", {}).get("sources", {})
    if "twitterapi" in sources:
        if "x" in sources:
            raise ValueError("Conflicting X source settings")
        sources["x"] = sources.pop("twitterapi")
    return tree
