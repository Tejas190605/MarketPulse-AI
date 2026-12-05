import torch
from transformers import AutoTokenizer
from transformers import AutoModelForSequenceClassification

MODEL_NAME = (
    "lxyuan/"
    "distilbert-base-multilingual-cased-sentiments-student"
)


class SentimentAnalyzer:

    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME
        )

        self.model = (
            AutoModelForSequenceClassification
            .from_pretrained(
                MODEL_NAME,
                use_safetensors=True
            )
        )

        self.model.eval()

    def analyze(self, texts):

        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            return []

        inputs = self.tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt"
        )

        with torch.inference_mode():
            logits = self.model(**inputs).logits
            probabilities = torch.softmax(
                logits, dim=1
            )

        results = []

        for row in probabilities.tolist():

            scores = {
                self.model.config.id2label[i].lower():
                    float(value)
                for i, value in enumerate(row)
            }

            label = max(scores, key=scores.get)

            sentiment_score = (
                scores["positive"] -
                scores["negative"]
            )

            results.append({
                "sentiment": label,
                "sentiment_score": round(
                    sentiment_score, 4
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
                )
            })

        return results


if __name__ == "__main__":

    analyzer = SentimentAnalyzer()

    samples = [
        (
            "English",
            "The company reported strong profits "
            "and better than expected earnings.",
            "positive"
        ),
        (
            "English",
            "The company suffered heavy losses "
            "and demand continues to decline.",
            "negative"
        ),
        (
            "English",
            "The company will release its quarterly "
            "financial report on Friday.",
            "neutral"
        ),
        (
            "Chinese",
            "騰訊業績超出預期，盈利大幅增長。",
            "positive"
        ),
        (
            "Chinese",
            "阿里巴巴股價大跌，公司面臨嚴重虧損。",
            "negative"
        ),
        (
            "Chinese",
            "公司將於星期五公布季度業績。",
            "neutral"
        ),
        (
            "Korean",
            "삼성전자의 실적이 크게 개선되었습니다.",
            "positive"
        ),
        (
            "Korean",
            "삼성전자 주가가 급락하고 손실이 증가했습니다.",
            "negative"
        ),
        (
            "Korean",
            "회사는 금요일에 실적을 발표할 예정입니다.",
            "neutral"
        )
    ]

    results = analyzer.analyze(
        [sample[1] for sample in samples]
    )

    correct = 0

    for sample, result in zip(samples, results):

        language, text, expected = sample

        matched = result["sentiment"] == expected
        correct += int(matched)

        print("\nLanguage:", language)
        print("Text:", text)
        print("Expected:", expected)
        print("Predicted:", result["sentiment"])
        print("Score:", result["sentiment_score"])
        print("Confidence:", result["confidence"])
        print("Match:", matched)

    print(
        f"\nSmoke test matches: "
        f"{correct}/{len(samples)}"
    )

    print("Sentiment analysis test completed.")
