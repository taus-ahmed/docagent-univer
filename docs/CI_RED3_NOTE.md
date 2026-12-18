Cause: the UI port moved Previous/Next out of ReviewPanel.tsx into ReviewPageViewer.tsx (stepPage from lib/reviewViewer.ts); the panel now calls pageList, not pageNav, so the literal `pageNav(doc.pages, page, meta?.page_count, meta?.selected_pages)` no longer exists.
Protects (E2 / RUN T19): a review record's page navigation is built from the record's pages, the page count and the selected pages, and previous/next step through that list.
Changed: test_control_e_every_review_action_... now asserts meta.page_count/selected_pages feed pageList(doc.pages, pageCount, readPages), that list is passed to ReviewPageViewer, and its Previous/Next use stepPage(pages, page, ±1).
Other frontend-reading tests (15 files): all pass; no other assertion changed. No application code touched.
Seen, not fixed (not this class): test_batch_end_to_end::test_nothing_is_left_at_processing fails when run after test_upload_tenancy.py or test_r5_job_template.py (jobs left at processing); passes alone.
