"""
FINAL TEST SCRIPT - Run this to test everything.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.capabilities.browser.test_taker import TestTaker

async def main():
    print("\n" + "=" * 60)
    print("🎯 AETHER TEST TAKER - FINAL VERSION")
    print("=" * 60)
    
    taker = TestTaker()
    
    def on_q(q):
        print(f"\n📝 {q.question_text[:100]}...")
        if q.options:
            for i, o in enumerate(q.options[:4]):
                print(f"   {chr(65+i)}. {o}")
    
    def on_a(a):
        print(f"✅ {a.answer} [{a.source}] ({a.confidence:.0%})")
    
    def on_p(p):
        print(f"   📊 {p.total_answered}/{p.total_attempted}")
    
    taker.on_question = on_q
    taker.on_answer = on_a
    taker.on_progress = on_p
    
    url = "https://www.w3schools.com/quiztest/quiztest.asp?qtest=PYTHON"
    
    print(f"\n🔗 {url}")
    print("Answering 5 questions...\n")
    
    try:
        result = await taker.take_test(url, max_questions=5)
        print(f"\n✅ DONE: {result['answered']} questions answered")
    except KeyboardInterrupt:
        print("\n⚠️ Stopped")
        taker.stop()
    except Exception as e:
        print(f"\n❌ {e}")
    finally:
        await taker.close()

if __name__ == "__main__":
    asyncio.run(main())