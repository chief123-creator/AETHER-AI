"""
Test memory subsystem.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.memory.memory_manager import MemoryManager
from src.tools.llm.base import MessageRole

def test():
    print("\n🧠 MEMORY SYSTEM TEST\n" + "=" * 50)
    
    mm = MemoryManager()
    
    # Test short-term memory
    print("\n📝 Short-term Memory:")
    mm.remember_message(MessageRole.USER, "My name is Rahul and I live in Mumbai")
    mm.remember_message(MessageRole.ASSISTANT, "Nice to meet you Rahul!")
    mm.remember_message(MessageRole.USER, "I love Python programming")
    
    print(f"  Messages: {mm.short_term.size}")
    print(f"  Context: {mm.short_term.get_conversation_text()[:200]}...")
    
    # Extract facts about user
    print("\n🔍 Extracting Facts:")
    for msg in mm.short_term.get_user_messages():
        mm.extract_facts_from_message(msg)
    
    # Test long-term memory
    print("\n💾 Long-term Memory:")
    mm.learn("Python", "Python is a high-level programming language")
    results = mm.recall("programming language", k=3)
    print(f"  Search results: {len(results)}")
    for r in results:
        print(f"  - {r.get('document', '')[:80]}...")
    
    # Test episodic memory
    print("\n📊 Episodic Memory:")
    task_id = mm.start_task("test", "Testing memory system")
    mm.complete_task(task_id, "All tests passed")
    
    # Preferences
    mm.episodic.set_preference("theme", "dark")
    pref = mm.episodic.get_preference("theme")
    print(f"  Preference 'theme': {pref}")
    
    # Stats
    print("\n📈 Memory Stats:")
    stats = mm.get_stats()
    print(f"  Short-term: {stats['short_term_messages']} messages")
    print(f"  Long-term: {stats['long_term_vectors']}")
    print(f"  User facts: {stats['user_facts']}")
    
    # User context
    print("\n👤 User Context:")
    context = mm.get_user_context()
    print(f"  {context[:300] if context else 'No context yet'}...")
    
    print("\n" + "=" * 50)
    print("✅ Memory system working!")

if __name__ == "__main__":
    test()