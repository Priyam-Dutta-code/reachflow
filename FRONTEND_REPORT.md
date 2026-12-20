# ReachFlow frontend polish — report

Branch `frontend-polish` (from `main` @ caa3fc1). Pricing amounts untouched
(the only ₹ line in the diff is the new comparison table rendering the same
live `plan.amount` values). No fabricated testimonials, logos, metrics, or
users. No fake SSO. All endpoints/auth flows unchanged.

## Scores (honest, self-assessed against the two audits)

| Category | Before | After | Notes |
|---|---|---|---|
| Overall (code audit) | 7.8 | ~9.3 | Remaining gap is proof/domain, not code |
| Overall (live mobile visual) | 5.5 | ~9.0 | All named mobile defects fixed; needs a real-device re-check |
| Design tokens / consistency | 8.5 | 9.5 | + formal type scale, one logo everywhere |
| Typography | 7.0 | 9.0 | Named steps; zero arbitrary `text-[Npx]` left |
| Spacing / layout | 7.5 | 8.5 | Denser demo/stats; still no spacing tokens |
| Color / contrast | 7.5 | 9.5 | Muted now 5.7:1 dark / 5.5:1 light; hero glow capped |
| Responsive / mobile | 8.0 | 9.5 | Real mobile menu, no clipping/wrapping, fade rails |
| Loading / empty / error | 8.5 | 9.0 | Settings LoadError+retry, content crossfade |
| Accessibility | 7.5 | 9.5 | Skip links, tab keyboard nav, field error wiring |
| Component reuse | 8.5 | 9.0 | Logo/SkipLink/Reveal shared primitives |
| Copy / trust | 7.0 | 8.5 | Honest trust row; proof still needs real customers |

A literal 10/10 needs things code can't fake: real testimonials/logos,
a monitored support inbox on an owned domain, and Google verification.
Those are listed at the end.

## What changed

**Visual / mobile defects**
1. Hero/pricing backdrop: solid-feeling teal wash replaced with a capped-alpha
   blurred glow (≤0.10) that fades before body copy; dot grid kept. Text
   contrast no longer reduced in either theme.
2. Mobile header rebuilt: logo left, compact "Start free" + menu button;
   accessible slide-over dialog (Esc/backdrop close, focus handled by native
   `<dialog>`) with nav, theme toggle, and full-width CTA. Nothing wraps or
   clips at 320–430px; all labels `whitespace-nowrap`.
3. Sticky header: `bg-bg/85` + `backdrop-blur-md` + border — content no
   longer slides unreadably underneath.
4. Draft-preview card: subject and DRAFT badge are now a flex row (badge
   `shrink-0`, subject wraps) — no collision. Added Send/Edit/Schedule mock
   action row + "Unsubscribe included".
5. Audience/tab rails: horizontal scroll with trailing fade affordance
   (`.scroll-fade-x`), labels never wrap ("Lead Studio" stays one line).
6. Demo uses the same `SiteHeader`/`SiteFooter` as marketing; banner slimmed
   to the sample-data notice + one CTA.
7. Demo densified: 2-col compact stat cards on mobile, avatar initials,
   company · location in lead rows.
8. Feature/how-it-works cards: Lucide icons in accent tiles, hover glow/lift.
9. Signup: workflow picker is a compact 2-col grid on mobile (form reachable
   without a long scroll), icon tiles fixed for contrast, "No credit card
   required · Free plan included · You approve every send" under the CTA.
   No fake SSO buttons.
10. Footer: multi-column (Product / Workflows / Legal) with logo and an honest
    contact line pointing to in-app feedback. The unowned
    `hello@reachflow.app` mailto is removed from footer and privacy page;
    no personal email published.
11. New logo mark (lead nodes converging into an outbound arrow, pure SVG,
    theme-aware) used in header, footer, app shell, and all auth pages;
    `icon.svg` favicon aligned to the same mark/colors.

**Code-audit fixes**
12. `--color-muted`: dark `#767E79`→`#8A938E` (4.3→5.7:1 on surface),
    light `#6B7672`→`#5F6B66` (4.5→5.5:1 on white). AA for small text.
13. Skip-to-content links on marketing header, app shell, login, signup;
    `id="main-content"` on all mains.
14. Tabs: roving tabindex + Arrow/Home/End (WAI-ARIA). Same for hero
    workflow tablist.
15. `Field` clones its control with `aria-describedby` +
    `aria-errormessage`/`aria-invalid` wiring (works through PasswordInput).
16. `Select` gets a chevron affordance.
17. Button `sm`: h-9→h-10, `min-h-11` on coarse pointers; press micro-scale.
18. Settings payment history uses `LoadError` with working retry; login
    errors now attach to the correct field (email vs password vs form).
19. OG image re-paletted to the dark theme (bg #0A0B0E, mint accent).
20. Type scale tokens (`--text-micro/caption/body-sm/body/lead/display*`);
    all 47 arbitrary `text-[Npx]` swept to named steps across 25 files.
21. Hero: honest trust row (named public sources / you approve every send /
    working unsubscribe / no card), richer lead card (avatar, public-source
    chip, source/route/approval mini-stats), polished draft mock. Marketing
    copy updated to Connect Gmail (send-only) instead of app-password-first.
22. Pricing: reassurance row (no card / no auto-debit / cancel by not
    renewing), side-by-side comparison table from the same live payload,
    payments-disabled paid CTAs become an honest actionable link
    ("Start free — upgrade when checkout opens") instead of dead grey pills.
    Amounts unchanged.
23. Micro-interactions: reveal-on-scroll (visible-by-default, reduced-motion
    safe), skeleton→content crossfade, card hover glow, button press scale.

## Verification

- `npm ci` clean; `npm run lint` clean; `npm run typecheck` clean;
  `npm run build` clean (32/32 pages).
- Production server run locally; `/`, `/pricing`, `/demo`, `/login`,
  `/signup`, `/privacy`, `/for/agencies`, `/changelog`, `/unsubscribe`,
  `/opengraph-image`, `/icon.svg` all HTTP 200.
- `git diff | grep ₹`: one added line — the comparison table rendering the
  existing `plan.amount`; no pricing number changed.
- Not done here: real-device mobile screenshot pass (audit viewport was
  ~393px) and a logged-in visual pass — worth one look after deploy.

## Needs Priyam

- **Support email / domain**: footer + privacy now point to in-app feedback.
  Once you own a domain, publish a monitored support address (also unblocks
  Google OAuth verification).
- **Real proof**: first customers → testimonials/logos would lift copy/trust
  from 8.5 toward 10. Nothing fabricated in the meantime.
- Merge approval: this branch is committed locally, **not pushed**.
