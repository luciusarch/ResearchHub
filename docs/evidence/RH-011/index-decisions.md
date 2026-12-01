# RH-011 · Aday indeks kararları

Dört indeks seçildi. Büyük ölçek için önceden belirlenmiş eşik ve iki dağılımın yönü birlikte okundu. Küçük etkili ve diğer dağılımda ters yönlü adaylar, ek indeks bakımını sınırlamak için dışarıda bırakıldı. Tablo tekil adayları gösterir. Tam örnekler, min/max, IQR ve planlar ayrı kanıtta. [Deney protokolü](../../PERFORMANCE_PLAN.md) · [Ölçümler](benchmark-results.json)

| Aday | Büyük dengeli ms | Büyük çarpık ms | Aday boyutu dengeli / çarpık (bayt) | Karar |
|---|---|---|---:|---|
| `application` | Q07 0.167 → 0.192 (-15.0%) | Q07 0.196 → 0.136 (+30.6%) | 49152 / 49152 | Reddedildi. Yalnız çarpık koşuda 0,060 ms kazanç ve dengelide 0,025 ms artış. Ek bakım yükü için kullanım tutarsız. |
| `audit_brin` | Q09 36.562 → 35.010 (+4.2%) | Q09 49.809 → 45.118 (+9.4%) | 24576 / 24576 | Reddedildi. Her iki büyük koşuda plan farkı %15 eşiğinin altında. Tablo 9.059–11.598 geçerli olay içeriyor. |
| `audit_btree` | Q09 36.562 → 32.419 (+11.3%) | Q09 49.809 → 44.304 (+11.1%) | 303104 / 385024 | Reddedildi. Her iki büyük koşuda %11 civarında azalma. 303.104–385.024 ek bayt için eşiğin altında. |
| `expense` | Q04 0.474 → 0.309 (+34.8%) | Q04 0.662 → 0.226 (+65.9%) | 188416 / 188416 | Tutuldu. Tek bütçede aynı toplam. Her iki büyük koşuda eşik geçti ve tampon toplamı 164’ten 41’e indi. |
| `kanban` | Q06 12.924 → 2.648 (+79.5%) | Q06 691.273 → 2.616 (+99.6%) | 5382144 / 5382144 | Tutuldu. Eşit proje/durum ve aralık koşulunu tarih sıralamasıyla birleştirdi. İki büyük koşuda güçlü etki. |
| `member` | Q02 14.438 → 3.753 (+74.0%) | Q02 1030.928 → 982.890 (+4.7%) | 1630208 / 1581056 | Tutuldu. Dengeli büyük projede güçlü, sıcak projede göreli kazanç sınırlı. Atanan üye ve durum filtresi diğer kalan sıralı sayfa ve Kanban indekslerinden farklı. |
| `membership` | Q05 0.228 → 0.263 (-15.4%) | Q05 0.388 → 0.190 (+51.0%) | 106496 / 106496 | Reddedildi. Çarpık koşuda 0,198 ms kazanç, dengelide ters yön. Üçüncü kuşak uygulama sorguları için genel ek indeks maliyeti ertelendi. |
| `mentor` | Q08 0.275 → 0.319 (-16.0%) | Q08 0.317 → 0.232 (+26.8%) | 139264 / 139264 | Reddedildi. Çarpık koşuda 0,085 ms kazanç, dengelide ters yön ve yüksek IQR. Küçük mutlak etki için tutulmadı. |
| `opportunity` | Q03 1.583 → 1.908 (-20.5%) | Q03 1.480 → 1.466 (+0.9%) | 40960 / 40960 | Reddedildi. Dengeli büyük koşuda maddi regresyon, çarpık koşuda belirgin fark yok. |
| `page` | Q01 17.851 → 2.702 (+84.9%)<br>Q01K 19.641 → 2.528 (+87.1%) | Q01 3251.557 → 3.167 (+99.9%)<br>Q01K 3479.950 → 4.812 (+99.9%) | 4079616 / 4079616 | Tutuldu. İlk ve sonraki sayfada sıralama ve LIMIT aynı kaldı. Her iki büyük koşu eşikleri geçti. |
| `skill` | Q10 0.090 → 0.084 (+6.7%) | Q10 0.092 → 0.089 (+3.3%) | 180224 / 180224 | Reddedildi. Sorgu yalnız yetkili öz beceriyi okur. Tamponlar aynı ve süre farkı eşiklerin altında. |

## Adayların SQL tanımı

```sql
CREATE INDEX ix_rh011_tasks_project_updated ON public.tasks (project_id, updated_at DESC, id DESC);
CREATE INDEX ix_rh011_tasks_member_state ON public.tasks (project_id, assignee_id, status);
CREATE INDEX ix_rh011_opportunity_window ON public.opportunities (status, closes_at, id);
CREATE INDEX ix_rh011_expense_budget_state ON public.expenses (budget_id, status);
CREATE INDEX ix_rh011_active_membership ON public.project_members (user_id, project_id) WHERE ended_at IS NULL;
CREATE INDEX ix_rh011_tasks_kanban ON public.tasks (project_id, status, due_at, id);
CREATE INDEX ix_rh011_application_call_state ON public.applications (opportunity_id, status, id);
CREATE INDEX ix_rh011_mentor_schedule ON public.mentor_sessions (advisor_id, status, scheduled_at, id);
CREATE INDEX ix_rh011_audit_clock_id ON public.audit_logs (occurred_at DESC, id DESC);
CREATE INDEX ix_rh011_audit_clock_brin ON public.audit_logs USING brin (occurred_at) WITH (pages_per_range=16);
CREATE INDEX ix_rh011_skill_proficiency ON public.user_skills (skill_id, proficiency, user_id);
```

Tekil aday her zaman 29 zorunlu indeksin üzerine eklendi. Proje, atanan kişi, durum, tarih ve bütçe eşitlik/sıra ihtiyaçları anahtar sırasını belirledi. Üye denemesinde kısmi indeksin koşulu `ended_at IS NULL` sorguyla aynı. B-tree audit aralık ve keyset sırasına aday, BRIN fiziksel zamansal ilişki için bağımsız adaydı. Skill indeksi yetkili öz profil sorgusuna göre denendi. Küresel aday veya öneri sorgusu açılmadı. PK/UNIQUE anahtarları ve bütünlük ifadeleri değişmedi.
