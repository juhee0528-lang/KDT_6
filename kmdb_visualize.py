#!/usr/bin/env python3
import argparse
import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import matplotlib.pyplot as plt


def load_payload(input_path=None, api_key=None, query=""):
    if input_path:
        with open(input_path, "r", encoding="utf-8") as f:
            return json.load(f)

    if api_key:
        base_url = "http://api.koreafilm.or.kr/openapi-data2/wisenut/search_api/search_json2.jsp"
        params = {
            "ServiceKey": api_key,
            "listCount": 20,
            "title": query or "기생충",
        }
        url = f"{base_url}?{urlencode(params)}"
        with urlopen(url) as response:
            return json.load(response)

    raise ValueError("입력 파일 또는 KMDB API 키가 필요합니다.")


def extract_items(payload):
    if isinstance(payload, dict):
        if "Data" in payload and payload.get("Data"):
            data = payload["Data"][0]
            if isinstance(data, dict):
                for key in ("Result", "result"):
                    if key in data:
                        return data[key]
        for key in ("Result", "result", "items"):
            if key in payload:
                return payload[key]
    if isinstance(payload, list):
        return payload
    return []


def normalize_item(item):
    if not isinstance(item, dict):
        return {}

    title = (
        item.get("title")
        or item.get("titleKor")
        or item.get("titleEng")
        or item.get("movieTitle")
        or "Unknown"
    )
    genre = item.get("genre") or item.get("genreNm") or ""
    nation = item.get("nation") or item.get("nationNm") or ""
    release_date = item.get("repRlsDate") or item.get("repRlsDate") or item.get("openDt") or item.get("prodYear") or ""

    year = None
    if release_date:
        match = re.search(r"(\d{4})", str(release_date))
        if match:
            year = int(match.group(1))

    return {
        "title": str(title),
        "genre": str(genre),
        "nation": str(nation),
        "year": year,
        "runtime": str(item.get("runtime") or item.get("runningTime") or ""),
        "rating": str(item.get("rating") or item.get("ratingGrade") or ""),
    }


def split_labels(text):
    if not text:
        return []
    return [part.strip() for part in re.split(r"[|,/]+", str(text)) if part.strip()]


def build_summary(records):
    genre_counter = Counter()
    nation_counter = Counter()
    year_counter = Counter()

    for record in records:
        for genre in split_labels(record.get("genre")):
            genre_counter[genre] += 1
        for nation in split_labels(record.get("nation")):
            nation_counter[nation] += 1
        if record.get("year"):
            year_counter[record["year"]] += 1

    return {
        "count": len(records),
        "genres": genre_counter,
        "nations": nation_counter,
        "years": year_counter,
    }


def save_visualization(summary, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle("KMDB 데이터 요약 시각화", fontsize=14, fontweight="bold")

    # Genre distribution
    if summary["genres"]:
        top_genres = summary["genres"].most_common(10)
        labels = [g[0] for g in top_genres]
        values = [g[1] for g in top_genres]
        axes[0].bar(labels, values, color="#4C78A8")
        axes[0].set_title("장르별 개수")
        axes[0].tick_params(axis="x", rotation=45)
    else:
        axes[0].text(0.5, 0.5, "데이터 없음", ha="center", va="center")
        axes[0].set_title("장르별 개수")

    # Nation distribution
    if summary["nations"]:
        top_nations = summary["nations"].most_common(10)
        labels = [n[0] for n in top_nations]
        values = [n[1] for n in top_nations]
        axes[1].pie(values, labels=labels, autopct="%1.1f%%", startangle=90)
        axes[1].set_title("국가별 비율")
    else:
        axes[1].text(0.5, 0.5, "데이터 없음", ha="center", va="center")
        axes[1].set_title("국가별 비율")

    # Release year trend
    if summary["years"]:
        years = sorted(summary["years"].keys())
        counts = [summary["years"][year] for year in years]
        axes[2].bar([str(y) for y in years], counts, color="#F58518")
        axes[2].set_title("연도별 개수")
        axes[2].tick_params(axis="x", rotation=45)
    else:
        axes[2].text(0.5, 0.5, "데이터 없음", ha="center", va="center")
        axes[2].set_title("연도별 개수")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    output_path = output_dir / "kmdb_overview.png"
    plt.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path


def main():
    parser = argparse.ArgumentParser(description="KMDB 데이터를 로드해 시각화합니다.")
    parser.add_argument("--input", help="로컬 JSON 파일 경로")
    parser.add_argument("--api-key", help="KMDB API 키")
    parser.add_argument("--query", default="", help="KMDB 검색 키워드")
    parser.add_argument("--output", default="output", help="이미지 저장 폴더")
    args = parser.parse_args()

    payload = load_payload(input_path=args.input, api_key=args.api_key, query=args.query)
    items = extract_items(payload)
    records = [normalize_item(item) for item in items]
    summary = build_summary(records)

    output_path = save_visualization(summary, args.output)

    print(f"총 {summary['count']}건 처리 완료")
    print("장르별 요약:")
    for genre, count in summary["genres"].most_common(10):
        print(f"- {genre}: {count}")
    print(f"이미지 저장 위치: {output_path}")


if __name__ == "__main__":
    main()
