# CampusFind – ERD and Model Guide

```mermaid
erDiagram
    USER ||--o| STUDENTPROFILE : has
    USER ||--o{ LOSTITEM : reports
    USER ||--o{ FOUNDITEM : reports
    CATEGORY ||--o{ LOSTITEM : classifies
    CATEGORY ||--o{ FOUNDITEM : classifies
    CAMPUSLOCATION ||--o{ LOSTITEM : "where lost"
    CAMPUSLOCATION ||--o{ FOUNDITEM : "where found"
    LOSTITEM ||--o{ ITEMMATCH : "is compared"
    FOUNDITEM ||--o{ ITEMMATCH : "is compared"
    FOUNDITEM ||--o{ CLAIM : "is claimed by"
    USER ||--o{ CLAIM : submits
    LOSTITEM |o--o{ CLAIM : "supports"
    CLAIM ||--o| HANDOVER : "ends with"
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ STATUSHISTORY : "changed by"
```

| # | Model | Purpose | Key relationships / rules |
|---|-------|---------|---------------------------|
| 1 | **User** (`accounts`) | Login account. `role` = student or admin; Django superusers count as admins. | Unique email. |
| 2 | **StudentProfile** | Student ID, department, phone, bio. | One-to-one with User (created by a signal). Unique student ID. |
| 3 | **Category** | Item category (Electronics, ID Card...). `is_sensitive` hides photos from the public. | Referenced with PROTECT, so a used category cannot be deleted. |
| 4 | **CampusLocation** | Named campus place with an `area` used for partial location matching. | Referenced with PROTECT. |
| 5 | **LostItem** | A lost report. Private `identifying_details`, photo, approval + item status. | FK reporter, category, location. Unique (reporter, title, category, date) stops duplicates. Indexes on title, status, date. |
| 6 | **FoundItem** | A found report (same fields + `currently_kept_at`). | Same as LostItem. |
| 7 | **ItemMatch** | Suggested lost↔found pair with a 0–100 score and the reasons (JSON). | Unique (lost, found). Index on score. |
| 8 | **Claim** | Ownership claim for a found item: explanation, private details, optional evidence, status, admin notes. | FK found item, claimant, optional own lost report. A partial unique constraint allows only one *active* claim per user per item. |
| 9 | **Notification** | In-app message with read/unread flag and link. | FK user. Index (user, is_read). |
| 10 | **Handover** | Record of the physical handover (who received, ID checked, notes). | One-to-one with Claim, so a claim can only be handed over once. |
| 11 | **StatusHistory** | Audit trail of status changes of reports and claims. | Stores object type + id, old/new status, who, note. |

Relationship summary: one User has many reports and claims (one-to-many); Category and Location each have many reports (one-to-many); LostItem and FoundItem are connected many-to-many *through* ItemMatch; Claim and Handover are one-to-one.

## Migration commands
```
python manage.py makemigrations accounts items claims notifications
python manage.py migrate
```

## Smart matching (items/matching.py)
| Factor | Max points | How |
|---|---|---|
| Item name | 30 | Best of text similarity (difflib) and word overlap |
| Category | 20 | Same category = 20 |
| Location | 20 | Same place = 20, same area = 10 |
| Date | 15 | Found 0–1 day after loss = 15 ... 30 days = 2; found before lost = 0 |
| Description keywords | 15 | Shared keywords (stop-words removed) |

Matches below **40%** are not shown. The score is a *suggestion*, never proof of ownership.
