# Rollback Guide

1. **Render Backend:** Open Render Dashboard → Service → *Events* → click **Rollback to previous deploy** on the last healthy commit.
2. **Cloudflare Pages:** Open Cloudflare Dashboard → Workers & Pages → *Deployments* → click **Rollback to this deployment**.
3. **Git:** Revert the offending commit cleanly (`git revert <sha> && git push origin main`) rather than force-pushing.
