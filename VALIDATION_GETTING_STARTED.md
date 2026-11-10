# T046 Validation - Getting Started

## Choose Your Validation Path

### 🚀 Path 1: Automated Validation (Recommended - 2 minutes)

```bash
# Run the auto-validation script
./QUICK_VALIDATION_T046.sh

# Expected output: ✅ VALIDATION COMPLETE
```

**What it does**:
- Runs 111 unit tests
- Verifies all event functions
- Checks domain model integration
- Confirms database models
- Validates API endpoints

**Result**: See green checkmarks confirming implementation

---

### 📖 Path 2: Reference Card (Quick - 5 minutes)

```bash
# View quick reference card
cat T046_VALIDATION_REFERENCE.txt

# or open in editor
nano T046_VALIDATION_REFERENCE.txt
```

**What it provides**:
- One-page validation summary
- Key commands you can run
- Manual testing scenarios
- Compliance checklist
- Performance metrics

**Result**: Understand the validation landscape at a glance

---

### 📚 Path 3: Comprehensive Guide (Thorough - 15 minutes)

```bash
# Read full validation guide
cat VALIDATION_T046.md

# or open in editor
nano VALIDATION_T046.md
```

**What it covers**:
1. **Automated Testing** - Run all test suites
2. **Manual Integration Testing** - Create test scenarios
3. **Database Inspection** - Query events directly
4. **WebSocket Validation** - Test real-time events
5. **Contract Validation** - Verify against spec
6. **Performance Validation** - Check speed metrics
7. **Compliance Checklist** - FR/contract requirements
8. **Authorization Testing** - Location scoping
9. **Troubleshooting** - If something doesn't work
10. **Validation Checklist** - Verification framework

**Result**: Deep understanding of implementation + ability to troubleshoot

---

### 📊 Path 4: Executive Summary (Overview - 3 minutes)

```bash
# Read validation summary
cat VALIDATION_SUMMARY_T046.md
```

**What it shows**:
- 7-layer validation approach
- Test evidence and results
- Event format validation
- Key scenarios tested
- Compliance status
- Files modified
- Performance metrics

**Result**: High-level overview of validation status

---

### 🔍 Path 5: Deep Dive - Implementation Details

```bash
# Read implementation document
cat T046_IMPLEMENTATION.md
```

**What it explains**:
- What was built (3 functions)
- How it works (event flow)
- Architecture decisions
- Event contracts
- Transaction guarantees
- WebSocket integration
- Testing results

**Result**: Complete technical understanding

---

## Recommended Validation Flow

### For Quick Verification (5 min)
```
1. Run: ./QUICK_VALIDATION_T046.sh
2. View: T046_VALIDATION_REFERENCE.txt
3. Done! Implementation is validated
```

### For Complete Understanding (20 min)
```
1. Run: ./QUICK_VALIDATION_T046.sh
2. Read: VALIDATION_SUMMARY_T046.md
3. Read: VALIDATION_T046.md
4. Read: T046_IMPLEMENTATION.md
5. Done! Fully informed on all aspects
```

### For Specific Scenarios (varies)
```
1. Low-stock event testing? → See VALIDATION_T046.md Section 2
2. WebSocket verification? → See VALIDATION_T046.md Section 4
3. Database queries? → See VALIDATION_T046.md Section 3
4. Authorization checks? → See VALIDATION_T046.md Section 7
5. Troubleshooting? → See VALIDATION_T046.md Section 9
```

---

## Quick Validation Commands Reference

### Run All Tests
```bash
cd backend && python3 -m pytest tests/ -v
# Expected: 111 PASSED
```

### Run Event Tests Only
```bash
cd backend && python3 -m pytest tests/unit/test_events.py -v
# Expected: 14/14 PASSED
```

### Run Inventory Tests Only
```bash
cd backend && python3 -m pytest tests/unit/test_inventory.py -v
# Expected: 8/8 PASSED
```

### Check Low-Stock Events in Database
```bash
sqlite3 app.db "SELECT * FROM event_records WHERE event_type = 'inventory.low_stock';"
```

### Check Menu Availability Events in Database
```bash
sqlite3 app.db "SELECT * FROM event_records WHERE event_type = 'location.availability_changed';"
```

### View Outbox Status
```bash
sqlite3 app.db "SELECT id, status, published_at FROM outbox_records LIMIT 10;"
```

---

## Validation Checklist

Use this to track your validation progress:

### Automated Validation
- [ ] Run `./QUICK_VALIDATION_T046.sh` → All tests pass
- [ ] Run `pytest tests/unit/test_events.py -v` → 14/14 pass
- [ ] Run `pytest tests/unit/test_inventory.py -v` → 8/8 pass

### Code Review
- [ ] Review `backend/app/services/inventory_events.py`
- [ ] Review `backend/app/domain/inventory/models.py`
- [ ] Review `backend/app/api/management/menu.py`
- [ ] Verify 3 functions exported: ✓ (publish_low_stock_event, publish_menu_availability_changed_event, check_and_publish_menu_availability_changes)

### Database Validation
- [ ] Check event_records table exists
- [ ] Check outbox_records table exists
- [ ] Query low-stock events exist
- [ ] Query menu availability events exist

### Event Format Validation
- [ ] Low-stock events have correct structure
- [ ] Menu availability events have correct structure
- [ ] All required fields present
- [ ] Timestamps are UTC ISO format

### Authorization Validation
- [ ] Location ID included in events
- [ ] Events are location-scoped
- [ ] No cross-location pollution
- [ ] WebSocket subscriptions respect authorization

### Performance Validation
- [ ] Test suite completes in < 10 seconds
- [ ] Event publishing < 10ms per event
- [ ] Database queries use indexes

### Compliance Validation
- [ ] Meets FR-017 requirements
- [ ] Meets FR-018 requirements
- [ ] Matches WebSocket event contract
- [ ] Specification compliance confirmed

---

## Expected Outcomes

### ✅ Successful Validation

All validation paths should show:
- ✅ All tests pass (111/111)
- ✅ Event functions work correctly
- ✅ Events stored in PostgreSQL
- ✅ Outbox records created
- ✅ Authorization enforced
- ✅ Location scoping works
- ✅ Performance acceptable

### ⚠️ If Issues Occur

1. **Tests fail**: Check backend logs, review error messages
2. **Event functions missing**: Ensure imports are correct
3. **Database issues**: Check tables exist with `sqlite3 app.db ".tables"`
4. **Permission denied**: Check file permissions with `chmod +x QUICK_VALIDATION_T046.sh`

See VALIDATION_T046.md Section 9 for troubleshooting guide.

---

## What Each Document Does

| Document | Purpose | Time | Audience |
|----------|---------|------|----------|
| QUICK_VALIDATION_T046.sh | Auto-run all validations | 2 min | Everyone |
| T046_VALIDATION_REFERENCE.txt | Quick reference card | 5 min | Everyone |
| VALIDATION_T046.md | Comprehensive guide | 30 min | Developers |
| VALIDATION_SUMMARY_T046.md | Executive summary | 5 min | Managers |
| T046_IMPLEMENTATION.md | Technical details | 10 min | Architects |

---

## Start Validating Now

### Quickest Path (2 minutes)
```bash
./QUICK_VALIDATION_T046.sh
# See ✅ VALIDATION COMPLETE
```

### Safest Path (5 minutes)
```bash
cat T046_VALIDATION_REFERENCE.txt
# Review checklist
# Run suggested commands
```

### Most Thorough Path (20+ minutes)
```bash
# Read all documents in this order:
cat VALIDATION_SUMMARY_T046.md
cat VALIDATION_T046.md
cat T046_IMPLEMENTATION.md
# Then run manual tests from VALIDATION_T046.md
```

---

## Next Steps After Validation

Once validation is complete:

1. ✅ **If all validations pass**:
   - Implementation is complete
   - Ready for T049 (REST/WebSocket contract review)
   - Ready for T050 (Security review)
   - Ready for T051 (Deployment docs)
   - Ready for T052 (End-to-end testing)

2. ⚠️ **If issues found**:
   - Refer to troubleshooting section
   - Check implementation files
   - Review error logs
   - Run individual tests

---

**Ready? Start with: `./QUICK_VALIDATION_T046.sh`**

