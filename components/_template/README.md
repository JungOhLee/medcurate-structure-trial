---
id: <폴더 이름과 같게>
title: <한국어 이름 (영문 id)>
order: 9
decides: <이 컴포넌트가 정하는 것, 한 줄>
owner: <roster.toml의 id>
status: draft
version: <xx-1>
paths: []
provides: []
consumes: []
last_reviewed: <YYYY-MM-DD>
---

# <한국어 이름>

새 컴포넌트를 만들 때: 이 폴더를 `components/<id>/`로 복사하고, 위의 값을 채운 뒤 `ws render`. README 지도에 자동으로 나타납니다.
없앨 때: `status: retired`로 바꾸고 `decisions.md`에 마지막 결정 한 줄을 남깁니다. 폴더는 지우지 않습니다.

## 무엇을 정하나

## 지금 (YYYY-MM-DD 기준)

## 다음

## 요청
<!-- 다른 컴포넌트에 보내는 요청. 형식: "- → <컴포넌트 id>: 내용". STATUS의 '열린 요청'에 모입니다. -->

## 최근 결정
<!-- ws:decisions -->
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험
<!-- ws:used-by -->
<!-- /ws:used-by -->

## 변형본
<!-- ws:variants -->
<!-- /ws:variants -->

## 열린 질문

## 파일
- [decisions.md](decisions.md): 결정 기록 (추가만, 고쳐 쓰지 않음)
- [interface.md](interface.md): 다른 컴포넌트에 주는 것과 받는 것
- [proposals/](proposals/): 합의 전 초안 (누구나 추가)
