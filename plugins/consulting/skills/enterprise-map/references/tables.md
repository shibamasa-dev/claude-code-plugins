# The seven tables

One CSV file per table, UTF-8 with a byte order mark so that Excel opens non-English text correctly, unless the user wants another form (one workbook with seven sheets, Markdown). Column names and contents are in the user's language; the English names below say what each column is for. Keep the names the same from one client to the next, so that maps can be compared and put together: take them from an earlier map or a guide when there is one, and for Japanese from the end of this file.

Add a column when the client needs it, and leave out one that does not matter for the purpose, except `source` and `certainty`. A column that is not known in every row but matters stays, for the client to fill in. Give every row a short id with the table's letter (`F01`, `S01`), keep an id once it was shown to anyone, and write ids, not names, where one table points at another. One row holds one item: "Order system and warehouse system" is two rows, and a hand-over with three kinds of data on different schedules is three. Papers that always travel together are one.

The examples are invented, for a made-up parts wholesaler.

## Functions (`functions.csv`, F)

What the company does, one row each, on about one page.

| Column | For |
|---|---|
| id, function | the client's own words. They must recognize their work |
| department | who does it. Several when it crosses departments |
| what it covers | one line, so two people do not mean different things by it |
| systems | ids, or "none" when it is confirmed that people do it by hand, or "not known" |
| standard | where it sits in the framework used for the gap check. Its own column, so the client's words stay the client's. Say when it is from memory |
| priority | why this one is worked out in steps, or not. Leave the column out until someone has chosen |
| source, certainty | |

`F03 | Order taking | Sales Administration | From the customer's order to a confirmed delivery date | A01 | Sell products and services (APQC, from memory, original not checked) | high: most complaints start here | Division of duties 2026-04, p.3 | confirmed`

A department name is not a description of duties. Rows made from a chart that shows only names are inferred, and so is which department does what.

## Steps (`steps.csv`, S)

Only for the priority functions.

| Column | For |
|---|---|
| id, function | the function's id |
| step | verb and object, as the source calls it |
| who | role or lane |
| system | id and whether the step reads or writes it, or "by hand" when the source shows it |
| in, out | documents and data |
| next | the next step's id. For a branch, one per outcome with its condition: `S07 if stock is short; S08 otherwise` |
| category | the framework category of this step, when one is used. It belongs on the step because one flow crosses several categories |
| source, certainty | |

The start (a customer calls, the month ends) and each end are worth a note. When one flow has a step that a similar flow lacks, keep the difference; do not complete it from the other one.

## Systems (`systems.csv`, A)

| Column | For |
|---|---|
| id, system | the name people use, with the formal one |
| role | what it does for which functions |
| owner, operator | who decides about it and who runs it, inside or outside the company |
| kind | package, service, in-house, spreadsheet. A spreadsheet that a function depends on is a system |
| users, volume | with the date of the figure |
| end of support, contract end | dates that force a decision. A planned renewal is not an end of support; give it its own column |
| status | in use, planned, being retired, as of the source's date. A planned system must not look like one in use |
| source, certainty | |

## Hand-overs (`handovers.csv`, H)

One arrow in a diagram can mean that data goes this way, that this starts that, or that this comes before that. Three columns keep them apart.

| Column | For |
|---|---|
| id, from, to | ids of systems, or a role or outside party. The direction the data goes, whichever side starts it. What a customer says or types at a counter goes to whoever does that step, and from the step to a system only when the source shows that second line. When only a connection is known, name the two ends and write "direction not known" |
| data | what is passed |
| way | API, file, shared database, looked up on a screen, typed again by hand, paper or a card handed over, phone |
| started by, timing | who or what starts it, and when: on each order, nightly, month end |
| order | what must be finished before it |
| step | the step id in which it happens |
| source, certainty | |

`H04 | A01 Order system | A03 Warehouse system | shipping request | file | A03 fetches it, every 30 min | after credit check (S05) | S06 | Interview, warehouse manager, 2026-05-12 | confirmed`

A line between two boxes in the client's own diagram confirms that they are connected. What passes, which way and when are not known until something says so; a line without a label gives you the two ends, and what you think it carries is inferred, also when a nearby label makes it likely:

`H05 | A03 Warehouse system | A04 Invoicing | shipped quantities (inferred: the line has no label) | not known | not known | not known | S09 | System chart 2025-11, p.1 | confirmed`

A box that stands for two rows of the systems table gets both ids in one hand-over.

## Data (`data.csv`, D)

| Column | For |
|---|---|
| id, data | customers, items, orders: what the business calls them |
| original | the system whose value counts when two differ |
| copies | the other systems that hold it, and the hand-over that fills each. While the original is not known, all the systems that hold it |
| kept by | who corrects it |
| source, certainty | |

## Problems (`problems.csv`, P)

| Column | For |
|---|---|
| id, problem | what goes wrong, for whom |
| rows | the ids that show it |
| effect | time, money, errors, risk, as a figure when a source has one |
| raised by | the client (who), or found in the tables |
| source, certainty | a cause you suspect is inferred, also when the problem is confirmed |

## Target and migration (`target.csv`, T)

| Column | For |
|---|---|
| id, system | the system's id, or a new one |
| choice | keep, replace, merge into (id), retire, build new |
| reason | problem ids and one line |
| what happens to its functions, hand-overs and data | so nothing falls away when it is retired |
| before it | ids of rows, decisions or dates that must come first |
| order | phase or sequence |
| depends on | what is not known yet and could change this choice |
| source, certainty | the client's own plan is a source; your proposal is inferred |

## Column names in Japanese

| Table | Columns |
|---|---|
| functions | `ID`, `業務`, `担当部門`, `内容`, `システム`, `枠組みとの対応`, `優先`, `出典`, `確度` |
| steps | `ID`, `業務`, `手順`, `担当`, `システム`, `入力`, `出力`, `次の手順`, `分類`, `出典`, `確度` |
| systems | `ID`, `システム`, `役割`, `所管`, `運用`, `種類`, `利用者と件数`, `サポート終了日`, `契約終了日`, `状態`, `出典`, `確度` |
| handovers | `ID`, `渡し元`, `渡し先`, `データ`, `方法`, `きっかけと時期`, `先に終わること`, `手順`, `出典`, `確度` |
| data | `ID`, `データ`, `正本`, `写し`, `直す人`, `出典`, `確度` |
| problems | `ID`, `問題`, `根拠の行`, `影響`, `指摘した人`, `出典`, `確度` |
| target | `ID`, `システム`, `方針`, `理由`, `業務・受け渡し・データの行き先`, `先に必要なこと`, `順番`, `未確認の条件`, `出典`, `確度` |

Certainty: `確認済み`, `推測`, `未確認`. Choice: `残す`, `替える`, `まとめる`, `やめる`, `新しく作る`. An added column goes before `出典`.
