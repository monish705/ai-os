"""
Web Search Tool - API-based (no browser, no captcha)

Uses DuckDuckGo Search API for reliable web search.
Falls back to browser-based search if API fails.
"""
import os
from typing import Optional, List, Dict

# Try to import DuckDuckGo search (renamed to ddgs)
try:
    from ddgs import DDGS
    DDGS_AVAILABLE = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        DDGS_AVAILABLE = True
    except ImportError:
        DDGS_AVAILABLE = False
        print("[SEARCH] ddgs not installed. Run: pip install ddgs")


class WebSearch:
    """
    Reliable web search using DuckDuckGo API.
    
    Features:
    - No captcha/blocking issues
    - No browser needed
    - Returns structured results
    """
    
    @staticmethod
    def search(query: str, max_results: int = 5) -> Dict:
        """
        Search the web using DuckDuckGo API.
        
        Args:
            query: Search query
            max_results: Maximum number of results to return
            
        Returns:
            dict with status, results, and summary
        """
        if not DDGS_AVAILABLE:
            return {
                "status": "error",
                "error": "duckduckgo_search not installed",
                "results": []
            }
        
        try:
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", ""),
                        "snippet": r.get("body", "")
                    })
            
            if not results:
                return {
                    "status": "no_results",
                    "error": "No results found",
                    "results": []
                }
            
            # Build a summary for the agent
            summary_parts = [f"Found {len(results)} results for '{query}':"]
            for i, r in enumerate(results[:3], 1):  # Top 3 for summary
                summary_parts.append(f"\n{i}. {r['title']}")
                summary_parts.append(f"   {r['snippet'][:200]}...")
            
            return {
                "status": "success",
                "results": results,
                "summary": "\n".join(summary_parts),
                "error": None
            }
            
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "results": []
            }
    
    @staticmethod
    def quick_answer(query: str) -> str:
        """
        Get a quick answer to a question.
        
        Args:
            query: Question to answer
            
        Returns:
            Answer string or error message
        """
        result = WebSearch.search(query, max_results=3)
        
        if result["status"] == "success":
            return result["summary"]
        else:
            return f"Search failed: {result.get('error', 'Unknown error')}"


# Convenience function
def search(query: str, max_results: int = 5) -> Dict:
    """Search the web"""
    return WebSearch.search(query, max_results)


def quick_answer(query: str) -> str:
    """Get quick answer to a question"""
    return WebSearch.quick_answer(query)


# =============================================================================
# TEST
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("WEB SEARCH TOOL TEST")
    print("=" * 60)
    
    if not DDGS_AVAILABLE:
        print("DuckDuckGo Search not installed!")
        print("Run: pip install duckduckgo_search")
        exit(1)
    
    # Test search
    query = "What is the capital of France?"
    print(f"\nQuery: {query}")
    
    result = search(query)
    print(f"Status: {result['status']}")
    print(f"Results: {len(result.get('results', []))}")
    
    if result["status"] == "success":
        print(f"\nSummary:\n{result['summary']}")
    else:
        print(f"Error: {result.get('error')}")
