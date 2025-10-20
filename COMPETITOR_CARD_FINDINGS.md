# Competitor Card Investigation Report

## ✅ COMPLETED: Typography Hierarchy (Option A)

Competitor names are now prominent (20px, 500 weight), Page IDs are appropriately subtle (14px, gray).

---

## 🔍 INVESTIGATION FINDINGS

### **Issue 1: Missing Ad Count & Last Updated Data**

**What You Expected to See:**
- Ad count: "234 ads"
- Last updated: "Updated 2h ago"

**What's Currently Shown:**
- Competitor Name
- Status (Active/Inactive)
- Priority (High/Medium/Low)
- Category
- Page ID
- Action buttons (Edit, Facebook, Ad Library)

**Root Cause Analysis:**

#### **Finding A: Data Not in JavaScript Object**

Looking at the `createCompetitorCard()` function in `competitors.html` (lines 530-570), the competitor object being passed contains:
```javascript
{
    name: "Nike Official",
    page_id: "3079444357358770",
    facebook_url: "https://...",
    category: "Sports",
    priority: "high",
    active: true
}
```

**Missing Fields:**
- `ad_count` - Not present in data
- `last_scraped` or `last_updated` - Not present in data

#### **Finding B: Backend API Doesn't Provide This Data**

The competitors are likely loaded from `/api/competitors` endpoint, but this endpoint only returns basic competitor metadata, NOT scraping results.

#### **Finding C: This Data Exists Elsewhere**

The ad count and last updated info likely exists in:
1. **Dashboard data** - Shows total ads per competitor
2. **Scraping history** - Shows when each competitor was last scraped

But these are **separate datasets** not joined with the competitor list.

---

### **Solution Options:**

#### **Option 1: Backend Enhancement (Recommended)**
Modify the `/api/competitors` endpoint to JOIN with ads data:
```python
# In app.py or wherever /api/competitors is defined
@app.route('/api/competitors')
def get_competitors():
    competitors = load_competitors()
    ads_data = load_ads_data()
    
    for competitor in competitors:
        # Count ads for this competitor
        competitor['ad_count'] = len([
            ad for ad in ads_data 
            if ad.get('page_id') == competitor['page_id']
        ])
        
        # Get last scraped time
        competitor_ads = [
            ad for ad in ads_data 
            if ad.get('page_id') == competitor['page_id']
        ]
        if competitor_ads:
            competitor['last_updated'] = max(
                ad.get('scraped_at') for ad in competitor_ads
            )
    
    return jsonify(competitors)
```

#### **Option 2: Frontend Calculation**
Load ads separately and calculate in JavaScript:
- More API calls
- Slower
- More complex frontend logic

#### **Option 3: Display Available Data Only**
Show what we have now, add count/date when available:
- Quick fix
- Not ideal UX

---

### **Issue 2: Black Border on Left Side of Cards**

**What You See:**
Some competitor cards have a black/dark border on the left side, others don't.

**Root Cause:**

#### **Finding: It's the Left Border from base.html**

In `base.html` (line 539-541), there's this CSS:
```css
.competitor-card {
    border-left: 3px solid var(--brand-primary);
}
```

This applies a **3px blue left border** to ALL competitor cards.

**But wait - you said BLACK border?**

Possible explanations:
1. **Inactive Competitors**: If `var(--brand-primary)` is dark/black for inactive state
2. **CSS Override**: Another style is overriding the color
3. **Browser Rendering**: Color appears darker due to adjacent elements

#### **Location in Code:**
- **base.html**: Line 539-541 (sets border for all competitor cards)
- **competitors.html**: Line 108-132 (competitor-card styling)

#### **Why Some Cards Have It and Others Don't:**

**Theory 1: Active vs Inactive**
Looking at line 151-156 in competitors.html:
```css
.competitor-card.inactive {
    opacity: 0.85;
    filter: grayscale(12%);
}
```

Inactive cards are slightly grayed out. The border might APPEAR black due to the grayscale filter!

**Theory 2: Last Card vs Others**
You mentioned "the last card" specifically - this might be a visual illusion due to:
- Different background color behind it
- Shadow effects
- Position relative to page edges

---

### **Visual Explanation:**

**Metric Cards** (top of page) have colored borders:
```css
.metric-card--emerald { border-left: 3px solid var(--success); }  /* Green */
.metric-card--rose { border-left: 3px solid var(--error); }       /* Red */
.metric-card--sky { border-left: 3px solid var(--info); }         /* Blue */
.metric-card--amber { ... }                                        /* Amber */
```

**Competitor Cards** have:
```css
.competitor-card { border-left: 3px solid var(--brand-primary); } /* Blue */
```

---

## 📋 **RECOMMENDATIONS**

### **For Missing Data:**
1. **Short-term**: Add placeholder text like "Data will be available after first scrape"
2. **Long-term**: Enhance backend API to include `ad_count` and `last_updated`

### **For Left Border:**
1. **Keep it consistent** - All cards should have the same border
2. **Or remove it entirely** if you don't like it
3. **Or use different colors** for active/inactive (green/gray)

---

## 🎯 **NEXT STEPS**

**What I Did:**
✅ Implemented Option A typography hierarchy
✅ Competitor names now prominent (20px)
✅ Page IDs now subtle (14px, gray)

**What You Need to Decide:**
1. **Ad Count & Last Updated**: Do you want me to add backend logic to include this data?
2. **Left Border**: Keep, remove, or style differently?

**What You Need to Check:**
1. Are the competitor cards now showing proper hierarchy?
2. Is the "black border" actually the blue `var(--brand-primary)` border?
3. Do you have scraping data that should be displayed but isn't?

---

## 🔧 **CODE LOCATIONS**

| What | File | Lines |
|------|------|-------|
| Competitor Card CSS | competitors.html | 108-164 |
| Card Rendering | competitors.html | 530-570 |
| API Data Loading | competitors.html | 420-430 |
| Base Border Style | base.html | 539-541 |
| Metric Cards | competitors.html | 53-67 |

---

**End of Investigation Report**
