"""
Test browser automation features.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capabilities.browser.test_taker import TestTaker
from src.capabilities.browser.web_researcher import WebResearcher
from src.utils.logger import get_logger

logger = get_logger(__name__)


async def test_research():
    """Test web research."""
    print("\n🔍 Testing Web Research\n")
    print("=" * 50)
    
    researcher = WebResearcher()
    
    topic = "Python programming language"
    print(f"Researching: {topic}\n")
    
    result = await researcher.research(topic, depth=2)
    
    print(f"Summary: {result.summary}\n")
    print("Key Points:")
    for point in result.key_points:
        print(f"  • {point}")
    print(f"\nSources: {len(result.sources)}")
    
    await researcher.close()
    
    print("\n" + "=" * 50)
    print("✅ Research test complete!")


async def test_test_taker():
    """Test test taker (requires actual test URL)."""
    print("\n📝 Testing Test Taker\n")
    print("=" * 50)
    
    # You can use a sample test URL
    test_url = input("Enter test URL (or press Enter to skip): ").strip()
    
    if not test_url:
        print("Skipping test taker (no URL provided)")
        return
    
    taker = TestTaker()
    
    def on_question(q):
        print(f"\n❓ Question: {q.question[:100]}...")
    
    def on_answer(a):
        print(f"✅ Answer: {a.answer} (confidence: {a.confidence:.0%})")
    
    def on_progress(p):
        print(f"📊 Progress: {p.questions_answered} questions answered")
    
    taker.on_question = on_question
    taker.on_answer = on_answer
    taker.on_progress = on_progress
    
    print(f"\nStarting test at: {test_url}")
    print("Press Ctrl+C to stop\n")
    
    try:
        result = await taker.take_test(test_url, max_questions=3)
        print(f"\n📊 Final: {result['questions_answered']} questions answered")
    except KeyboardInterrupt:
        print("\n\n⚠️ Test stopped by user")
        taker.stop()
    
    await taker.close()
    
    print("\n" + "=" * 50)
    print("✅ Test taker test complete!")


async def main():
    """Run all browser tests."""
    print("\n" + "=" * 60)
    print("🧪 AETHER BROWSER AUTOMATION TEST SUITE")
    print("=" * 60)
    
    # Test research
    await test_research()
    
    print("\n" + "-" * 40 + "\n")
    
    # Test test taker
    await test_test_taker()
    
    print("\n" + "=" * 60)
    print("🎉 All browser tests complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())