#!/usr/bin/env python3
"""
Test the RAG search pipeline from the command line.

Embeds the query, applies the ownership filter, and prints the top-k results
with cosine similarity scores and source paths — identical to what the
search service returns from GET /v1/search.

Usage (run from project root):
    python utils/rag_search_cli.py --query "what certifications do I have" --user <owner>
    python utils/rag_search_cli.py --query "family album" --user <shared-owner> --top-k 10
    python utils/rag_search_cli.py --query "test" --no-filter   # search without owner filter
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.config import load_config, shared_owner  # noqa: E402

from ragnart.collection import alias_name, get_client
from ragnart.search import resolve_max_hits_per_source, search_rag


def _display_name(r: dict, width: int = 38) -> str:
    """
    The File/Title column of one hit: the session title for a chat, else the file name. A picture hit ends in
    ' [picture p<N>]', the page or slide the picture sits on, so the answering session knows where to open the file.
    """
    ftype = r.get("file_type", "")
    stitle = r.get("session_title", "")
    base = stitle if ftype in ("claude_chat", "opencode") and stitle else r.get("file_name", "")
    if r.get("chunk_kind") == "picture":
        marker = f" [picture p{r.get('page', 0)}]"
        return base[: width - len(marker)] + marker
    return base[:width]


async def run(query: str, user_id: str | None, top_k: int, qdrant_url: str, rag_cfg: dict, collection_name: str, file_types: list[str] | None = None, score_threshold: float = 0.0, rerank: bool | None = None, max_hits_per_source: int | None = None, shared_owner_id: str | None = None) -> None:
    qdrant_client = get_client(qdrant_url)

    # search_rag() returns (results, reranked, good_hits). This CLI does not print the verdict yet.
    results, _reranked, _good_hits = await search_rag(
        query=query,
        user_id=user_id,
        limit=top_k,
        qdrant_client=qdrant_client,
        rag_cfg=rag_cfg,
        collection_name=collection_name,
        file_types=file_types,
        score_threshold=score_threshold,
        rerank=rerank,
        max_hits_per_source=max_hits_per_source,
        shared_owner=shared_owner_id,
    )

    if not results:
        print("No results found.")
        return

    print(f"\n{len(results)} result(s) for query: {query!r}  (user_id={user_id})\n")

    # Check if any result has a rerank_score field
    has_rerank = any("rerank_score" in r for r in results)

    if has_rerank:
        print(f"{'#':<3}  {'Score':>6}  {'Rerank':>7}  {'File/Title':<40}  Source")
        print("─" * 110)
        for i, r in enumerate(results, 1):
            ftype  = r.get("file_type", "")
            stitle = r.get("session_title", "")
            display = _display_name(r)
            rr = r.get("rerank_score", 0.0)
            print(f"{i:<3}  {r['score']:>6.4f}  {rr:>+7.2f}  {display:<40}  {r['source_path']}")
    else:
        print(f"{'#':<3}  {'Score':>6}  {'File/Title':<40}  Source")
        print("─" * 100)
        for i, r in enumerate(results, 1):
            ftype  = r.get("file_type", "")
            stitle = r.get("session_title", "")
            display = _display_name(r)
            print(f"{i:<3}  {r['score']:>6.4f}  {display:<40}  {r['source_path']}")

    print()
    if results:
        print("── Top result content (parent_text) ─────────────────────────────────────")
        print(results[0]["content"][:800])
        if len(results[0]["content"]) > 800:
            print(f"  ... [{len(results[0]['content'])} chars total]")


def positive_int(value: str) -> int:
    """argparse type: accept only integers >= 1 (matches the service's ge=1 on max_hits_per_source)."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be an integer, got {value!r}")
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be >= 1, got {number}")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Test RAG search from the command line")
    parser.add_argument("--query", required=True, help="Search query")
    parser.add_argument("--user", metavar="OWNER", default=None,
                        help="Owner filter, e.g. <owner> (required unless --no-filter)")
    parser.add_argument("--no-filter", action="store_true",
                        help="Search all documents regardless of owner")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results (default: 5)")
    parser.add_argument("--file-types", nargs="+", metavar="TYPE",
                        help="Filter by file type(s): pdf, pptx, ppt, docx, ipynb, md, yaml, txt, claude_chat")
    parser.add_argument("--score-threshold", type=float, default=0.0, metavar="FLOAT",
                        help="Minimum cosine score to include (0=no filter, e.g. 0.50)")
    parser.add_argument("--no-rerank", action="store_true",
                        help="Disable cross-encoder reranking (use Qdrant cosine order only)")
    parser.add_argument("--max-hits-per-source", type=positive_int, default=None, metavar="N",
                        help="Per-source cap on results (default: ragnart.yaml rag.search.max_hits_per_source)")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args()

    if not args.no_filter and not args.user:
        parser.error("Provide --user OWNER or --no-filter")

    user_id = None if args.no_filter else args.user

    # The configuration comes from --config or RAGNART_CONFIG (ragnart/config.py).
    config = load_config(args.config)

    rag_cfg = config["rag"]
    alias = alias_name(config["registry"]["name"])

    rerank = False if args.no_rerank else None

    # Resolve the cap here with the same helper search_rag() uses, so the value is
    # the one actually applied (CLI flag if given, otherwise ragnart.yaml).
    max_hits = resolve_max_hits_per_source(args.max_hits_per_source, rag_cfg)

    asyncio.run(run(args.query, user_id, args.top_k, rag_cfg["qdrant_url"], rag_cfg, alias, file_types=args.file_types or None, score_threshold=args.score_threshold, rerank=rerank, max_hits_per_source=max_hits, shared_owner_id=shared_owner(config)))


if __name__ == "__main__":
    main()
