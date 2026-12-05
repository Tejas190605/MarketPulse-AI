import re
import torch

from transformers import AutoTokenizer
from transformers import AutoModelForSequenceClassification

MODEL_NAME = "Kenpache/flame2"


def detect_language(text):
    korean = len(re.findall(r"[\uac00-\ud7af]", text))
    chinese = len(re.findall(r"[\u3400-\u9fff]", text))

    if korean > 0 and korean >= chinese:
        return "KO"

    if chinese > 0:
        return "ZH"

    return "EN"


class FinancialSentimentAnalyzer:

    def __init__(self):
        print("Loading financial sentiment model...")

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME,
            trust_remote_code=False
        )

        self.model = (
            AutoModelForSequenceClassification
            .from_pretrained(
                MODEL_NAME,
                use_safetensors=True,
                trust_remote_code=False
            )
        )

        self.model.eval()

        print("Model loaded successfully.")
        print("Model labels:", self.model.config.id2label)

    def analyze(self, texts, languages=None):

        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            return []

        if languages is None:
            languages = [
                detect_language(text)
                for text in texts
            ]

        if len(languages) != len(texts):
            raise ValueError("Language count mismatch")

        inputs_text = [
            f"[{lang}] {text}"
            for lang, text in zip(languages, texts)
        ]

        inputs = self.tokenizer(
            inputs_text,
            padding=True,
            truncation=True,
            max_length=128,
            return_tensors="pt"
        )

        with torch.inference_mode():
            logits = self.model(**inputs).logits
            probabilities = torch.softmax(
                logits, dim=1
            )

        results = []

        for language, row in zip(
            languages, probabilities.tolist()
        ):

            scores = {
                self.model.config.id2label[i].lower():
                    float(value)
                for i, value in enumerate(row)
            }

            if set(scores) != {
                "negative", "neutral", "positive"
            }:
                raise ValueError(
                    f"Unexpected model labels: {scores}"
                )

            label = max(scores, key=scores.get)

            results.append({
                "language": language,
                "sentiment": label,
                "sentiment_score": round(
                    scores["positive"] -
                    scores["negative"], 4
                ),
                "confidence": round(
                    scores[label], 4
                ),
                "positive": round(
                    scores["positive"], 4
                ),
                "neutral": round(
                    scores["neutral"], 4
                ),
                "negative": round(
                    scores["negative"], 4
                ),
                "model": MODEL_NAME
            })

        return results


if __name__ == "__main__":

    analyzer = FinancialSentimentAnalyzer()

    samples = [
        ("EN",
         "The company reported strong profits and better than expected earnings.",
         "positive"),

        ("EN",
         "The company suffered heavy losses and demand continues to decline.",
         "negative"),

        ("EN",
         "The company will release its quarterly financial report on Friday.",
         "neutral"),

        ("ZH",
         "騰訊業績超出預期，盈利大幅增長。",
         "positive"),

        ("ZH",
         "阿里巴巴股價大跌，公司面臨嚴重虧損。",
         "negative"),

        ("ZH",
         "公司將於星期五公布季度業績。",
         "neutral"),

        ("KO",
         "삼성전자의 실적이 크게 개선되었습니다.",
         "positive"),

        ("KO",
         "삼성전자 주가가 급락하고 손실이 증가했습니다.",
         "negative"),

        ("KO",
         "회사는 금요일에 실적을 발표할 예정입니다.",
         "neutral")
    ]

    correct = 0
    language_results = {}

    for language, text, expected in samples:

        result = analyzer.analyze(
            [text], [language]
        )[0]

        matched = result["sentiment"] == expected
        correct += int(matched)

        if language not in language_results:
            language_results[language] = [0, 0]

        language_results[language][0] += int(matched)
        language_results[language][1] += 1

        print("\nLanguage:", language)
        print("Text:", text)
        print("Expected:", expected)
        print("Predicted:", result["sentiment"])
        print("Score:", result["sentiment_score"])
        print("Confidence:", result["confidence"])
        print("Match:", matched)

    print("\nLANGUAGE-WISE RESULTS")

    for language, values in language_results.items():
        print(
            f"{language}: "
            f"{values[0]}/{values[1]}"
        )

    print(f"\nSmoke test matches: {correct}/9")
    print("Previous model: 4/9")
    print("Financial sentiment test completed.")
