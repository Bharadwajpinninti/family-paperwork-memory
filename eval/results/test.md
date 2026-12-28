| Field | 1 rules, plain OCR | 2 rules, better OCR | 3 AI, simple prompt | 4 AI, careful prompt | 5 AI, careful prompt + Python check | 6 same + our classifier (the app) |
|---|---|---|---|---|---|---|
| paper_type | 68% | 72% | 58% | 90% | 90% | 94% |
| item | 8% | 8% | 65% | 100% | 100% | 100% |
| shop | 30% | 30% | 96% | 100% | 100% | 100% |
| amount | 60% | 62% | 54% | 96% | 96% | 96% |
| purchase_date | 32% | 38% | 98% | 100% | 100% | 100% |
| due_date | 88% | 88% | 48% | 96% | 100% | 100% |
| expiry_date | 92% | 92% | 68% | 80% | 96% | 96% |
| warranty_months | 92% | 100% | 78% | 98% | 98% | 98% |
| is_paid | 88% | 88% | 42% | 98% | 98% | 98% |
| ALL | 63% | 65% | 68% | 95% | 98% | 98% |
| *values wrong* | 58 | 58 | 43 | 7 | 5 | 3 |
| *values missed* | 103 | 94 | 0 | 1 | 3 | 3 |
| *values invented* | 1 | 0 | 100 | 13 | 3 | 3 |

| Papers | Count | 1 rules, plain OCR | 2 rules, better OCR | 3 AI, simple prompt | 4 AI, careful prompt | 5 AI, careful prompt + Python check | 6 same + our classifier (the app) |
|---|---|---|---|---|---|---|---|
| look: clean | 10 | 66% | 66% | 69% | 98% | 100% | 100% |
| look: photo | 20 | 65% | 65% | 68% | 96% | 97% | 98% |
| look: hard | 10 | 51% | 61% | 63% | 91% | 96% | 97% |
| look: pdf | 10 | 70% | 70% | 70% | 95% | 98% | 98% |
| layouts seen in practice | 15 | 80% | 83% | 67% | 97% | 98% | 100% |
| layouts never seen | 35 | 56% | 58% | 68% | 94% | 97% | 97% |
