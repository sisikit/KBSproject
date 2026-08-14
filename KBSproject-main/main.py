# --- أسطر الترقيع لحل مشكلة collections.Mapping في إصدارات بايثون الحديثة ---
import collections
import collections.abc

collections.Mapping = collections.abc.Mapping
# -------------------------------------------------------------------------

import sys
from nlp_processor import process_sentence_for_i3rab


def print_result(res):
    """طباعة مبسطة تعرض الكلمة بتشكيلها وإعرابها النحوي فقط"""
    print(f"الكلمة: {res['word']} [{res['diac']}]")
    print(f"  الإعراب: {res['irab']}")
    print("-" * 30)


def start_engine():
    print("\n--- مرحباً بك في محرك الإعراب الصرفي للأفعال ---")
    print("اكتب 'خروج' أو 'exit' لإنهاء البرنامج.\n")

    while True:
        try:
            user_input = input("أدخل الجملة العربية المراد تحليلها: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nشكراً لاستخدامك المحرك!")
            break

        match user_input.lower():
            case 'exit' | 'خروج' | '':
                print("شكراً لاستخدامك المحرك!")
                break
            case _:
                # تقسيم النص المدخل بناءً على السطور البرمجية لدعم اللصق المتعدد للجمل
                sentences = [s.strip() for s in user_input.split('\n') if s.strip()]

                for sentence in sentences:
                    try:
                        # استدعاء المحرك مع الجملة الحالية
                        analysis_results = process_sentence_for_i3rab(sentence)

                        print("\n" + "=" * 50)
                        print(f"تحليل جملة: '{sentence}'")
                        print("=" * 50)

                        for res in analysis_results:
                            print_result(res)

                    except Exception as e:
                        print(f"حدث خطأ أثناء معالجة جملة '{sentence}': {e}")


match __name__:
    case "__main__":
        start_engine()