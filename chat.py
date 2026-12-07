"""
Test the assistant from the terminal (no WhatsApp, nothing saved to `messages`).

  python chat.py                      # run the built-in test questions
  python chat.py "بكام الكباب؟"        # ask specific questions
  python chat.py -i                   # interactive chat with memory
"""

import sys

import config
from answer import answer
from db import get_business

TEST_QUESTIONS = [
    "السلام عليكم",
    "بكام الكباب؟",
    "عايز نص كيلو كفتة وطحينة وعيشتين، الحساب كام؟",
    "التوصيل لمصر الجديدة بكام؟",
    "بتوصلوا المعادي؟",
    "أقل طلب كام؟",
    "فاتحين لحد امتى؟",
    "ينفع أدفع إنستاباي؟",
    "الأوردر بياخد قد إيه؟",
    "ينفع ألغي الطلب بعد ما خرج؟",
    "بكام الشاورما؟",
    "العنوان فين؟",
    "مين كسب كاس العالم؟",
]


def ask(business: dict, question: str, history: list[dict]) -> str:
    reply, tool_log = answer(question, history, business)
    print(f"\n👤 {question}")
    for t in tool_log:
        print(f"   🔧 {t['tool']} {t['query']}")
        for c in t["chunks"]:
            mark = "+" if c["similarity"] >= config.MIN_SIMILARITY else "-"
            print(f"      {mark} [{c['similarity']:.3f}] {c['content'][:50]}...")
    print(f"🤖 {reply}")
    return reply


def main() -> None:
    business = get_business(config.BUSINESS_ID)
    if not business:
        raise SystemExit(f"No business with id {config.BUSINESS_ID}.")
    print(f"Testing: {business['name']} (id {business['id']})")

    args = sys.argv[1:]
    if args == ["-i"]:
        history: list[dict] = []
        print("Type a question (empty line to quit).")
        while q := input("\n> ").strip():
            reply = ask(business, q, history)
            history += [{"role": "user", "content": q}, {"role": "assistant", "content": reply}]
        return

    for q in args or TEST_QUESTIONS:
        ask(business, q, [])


if __name__ == "__main__":
    main()
