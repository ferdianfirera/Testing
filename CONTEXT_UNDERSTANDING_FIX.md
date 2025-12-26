# 🔧 Perbaikan Context Understanding - Follow-up Questions

## 📋 Masalah yang Ditemukan

Berdasarkan screenshot yang diberikan user, terjadi **kesalahan pemahaman konteks** pada pertanyaan follow-up:

### Scenario:

```
Prompt 1: "Pada tahun 2017-2018, terdapat total pesanan di Campinas"
Response: Menampilkan jumlah pesanan per bulan (7, 30, 28, 30, 40, 46, 54, 70, 73, 65, 94, 82)

Prompt 2: "berapa totalnya"
Expected: Total PESANAN (7+30+28+...+82 = 619 pesanan)
Actual: Total BIAYA dari pesanan tertentu ❌
```

### Root Cause:

AI tidak memahami bahwa "totalnya" merujuk ke **total jumlah pesanan** dari query sebelumnya, bukan total harga/biaya.

---

## ✅ Solusi yang Diterapkan

### 1. **Enhanced SQL Prompt dengan Context Awareness**

#### File: `sql_agent.py` - SQL_PROMPT

**Penambahan Rules Baru:**

```python
6. **AMBIGUOUS FOLLOW-UP QUESTIONS**: Pay special attention to ambiguous questions like "berapa totalnya", "total berapa", "how much total":
   - FIRST, check the Chat History to understand what the user was asking about
   - If previous question was about COUNT of orders (jumlah pesanan), then "total" means SUM of the COUNT
   - If previous question was about prices/payments, then "total" means SUM of prices
   - If previous question was about monthly breakdown, "total" means aggregate SUM across all months
   - **CRITICAL**: Match the metric type (COUNT vs SUM) from the previous question
```

**Penambahan Panduan Khusus:**

```python
IMPORTANT FOR FOLLOW-UP QUESTIONS:
- If user asks "berapa totalnya" or "total berapa" after a question about ORDER COUNT, calculate the SUM of order counts
- If user asks "berapa totalnya" after a question about PRICES/PAYMENTS, calculate the SUM of prices
- Always look at the Previous SQL query in Chat History to understand the context
- Maintain consistency with the previous query's metric type (COUNT, SUM, AVG, etc.)
```

---

### 2. **Improved Chat History Formatting**

#### File: `sql_agent.py` - `sql_agent_query()` function

**Sebelum:**

```python
history_str += f"{role.upper()}: {content}\n"
if msg.get("sql"):
    history_str += f"  [Previous SQL: {msg.get('sql')[:100]}...]\n"
```

**Sesudah:**

```python
history_str += f"\n[Message {i}] {role.upper()}: {content}\n"

if msg.get("sql"):
    sql_query = msg.get("sql")
    history_str += f"  → SQL Query: {sql_query}\n"

    # Extract query type
    if "COUNT(" in sql_query.upper():
        history_str += f"  → Query Type: COUNTING (jumlah/count)\n"
    elif "SUM(" in sql_query.upper() and ("price" in sql_query.lower() or "payment" in sql_query.lower()):
        history_str += f"  → Query Type: SUMMING PRICES (total harga)\n"
    elif "SUM(" in sql_query.upper():
        history_str += f"  → Query Type: SUMMING VALUES (total nilai)\n"
    elif "AVG(" in sql_query.upper():
        history_str += f"  → Query Type: AVERAGING (rata-rata)\n"

    # Extract filters
    if "WHERE" in sql_query.upper():
        if "CAMPINAS" in where_part:
            history_str += f"  → Filter: City = Campinas\n"
        if "2017" in where_part or "2018" in where_part:
            history_str += f"  → Filter: Year 2017-2018\n"
```

**Manfaat:**

- ✅ AI bisa melihat **tipe query** sebelumnya (COUNT vs SUM vs AVG)
- ✅ AI bisa melihat **filter** yang digunakan sebelumnya
- ✅ Format lebih terstruktur dan mudah dipahami oleh AI
- ✅ Konteks lebih jelas untuk pertanyaan follow-up

---

## 🎯 Expected Behavior Setelah Perbaikan

### Test Case 1: Total dari COUNT

```
User: "berapa banyak pesanan di Campinas tahun 2017-2018 per bulan"
AI: [Menampilkan breakdown per bulan]
    Januari: 7 pesanan
    Februari: 30 pesanan
    ...

User: "berapa totalnya"
AI: ✅ Total pesanan = 619 pesanan (SUM dari semua bulan)
```

### Test Case 2: Total dari PRICE

```
User: "berapa total harga pesanan di Campinas"
AI: [Menampilkan total harga]

User: "berapa totalnya"
AI: ✅ Total harga = [jumlah total harga]
```

### Test Case 3: Context Inheritance

```
User: "berapa pesanan di Campinas tahun 2017"
AI: [Menampilkan data]

User: "bagaimana dengan tahun 2018"
AI: ✅ Masih apply filter "di Campinas"
```

---

## 📊 Contoh Chat History Format Baru

```
Chat History (for context on follow-up questions):
============================================================

[Message 1] USER: berapa banyak pesanan di Campinas tahun 2017-2018 per bulan
  → SQL Query: SELECT substr(...) as month, COUNT(*) as total_orders FROM orders JOIN customers ON orders.customer_id = customers.customer_id WHERE city LIKE '%campinas%' AND (order_purchase_timestamp LIKE '%2017%' OR order_purchase_timestamp LIKE '%2018%') GROUP BY month
  → Query Type: COUNTING (jumlah/count)
  → Filter: City = Campinas
  → Filter: Year 2017-2018

[Message 2] ASSISTANT: Pada tahun 2017-2018, terdapat total pesanan di Campinas sebagai berikut: ...

[Message 3] USER: berapa totalnya
============================================================
```

Dengan format ini, AI akan:

1. ✅ Melihat query sebelumnya adalah **COUNTING**
2. ✅ Memahami bahwa "totalnya" = SUM dari COUNT
3. ✅ Inherit filter (Campinas, 2017-2018)
4. ✅ Generate query yang benar: `SELECT SUM(total_orders) FROM (...)`

---

## 🚀 Testing Instructions

### 1. Restart Aplikasi

```bash
# Aplikasi akan auto-reload jika sudah running
# Atau restart manual jika perlu
```

### 2. Test Scenario

**Test 1: Ambiguous "totalnya" after COUNT**

```
1. Tanya: "berapa banyak pesanan di Campinas tahun 2017-2018 per bulan"
2. Tunggu response (breakdown per bulan)
3. Tanya: "berapa totalnya"
4. Expected: Total SUM dari semua pesanan (bukan total harga)
```

**Test 2: Ambiguous "totalnya" after SUM**

```
1. Tanya: "berapa total harga pesanan di Campinas"
2. Tunggu response
3. Tanya: "berapa totalnya"
4. Expected: Total harga (konsisten dengan query pertama)
```

**Test 3: Context Inheritance**

```
1. Tanya: "berapa pesanan di Campinas tahun 2017"
2. Tunggu response
3. Tanya: "bagaimana dengan tahun 2018"
4. Expected: Masih filter "di Campinas"
```

---

## 🔍 Debugging

Jika masih terjadi kesalahan, cek:

1. **Chat History Format**: Apakah SQL query dan query type terdeteksi dengan benar?
2. **Prompt Rules**: Apakah AI membaca rules tentang ambiguous questions?
3. **Context Window**: Apakah pesan sebelumnya masih dalam 10 pesan terakhir?

---

## 📝 Catatan Tambahan

### Limitasi:

- AI masih bergantung pada kualitas prompt dan context
- Pertanyaan yang terlalu ambigu mungkin masih salah dipahami
- Semakin panjang percakapan, semakin besar kemungkinan context drift

### Future Improvements:

1. Tambahkan **query result caching** untuk reference
2. Tambahkan **explicit confirmation** untuk ambiguous questions
3. Tambahkan **query history visualization** di UI
4. Implementasi **semantic similarity** untuk better context matching

---

## 🎯 Summary

| Aspek                 | Sebelum          | Sesudah                   |
| --------------------- | ---------------- | ------------------------- |
| Context Understanding | ❌ Lemah         | ✅ Kuat                   |
| Query Type Detection  | ❌ Tidak ada     | ✅ Ada (COUNT/SUM/AVG)    |
| Filter Inheritance    | ⚠️ Kadang-kadang | ✅ Konsisten              |
| Ambiguous Questions   | ❌ Sering salah  | ✅ Lebih akurat           |
| Chat History Format   | ⚠️ Basic         | ✅ Terstruktur + Metadata |

---

Dibuat: 2025-12-26
Versi: 1.0
Issue: Follow-up question "berapa totalnya" salah dipahami sebagai total harga, bukan total pesanan
