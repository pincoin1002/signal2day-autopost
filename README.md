# signal2day-autopost

每天 08:00（台灣時間）自動把 `schedule.json` 當天那篇發到 Threads（@signal2day）：主文配運勢圖，接著兩則留言（牡羊–處女、天秤–雙魚）。

- 排程範圍：2027-01-15 到 2028-12-31（1/14 以前由 Threads 內建排程發）
- 改文案：編輯 `schedule.json`（`t` 主文、`r1` `r2` 留言，每則 500 字內）
- 圖片：發文當下由 `render.py` 畫出，存到 `img/`
- 手動補發或測試：Actions → daily-post → Run workflow（可填 force_date、dry_run=1）
- 發過的紀錄：`posted.json`（同一天同一則不會重複發）
- Secret：`THREADS_TOKEN`（@signal2day 的長期權杖，每次執行會自動續期）
