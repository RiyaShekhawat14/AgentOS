// Lets TypeScript understand image imports (like the landing page photos) even before
// `next build` has created next-env.d.ts, which is not committed. CI type-checks first.
/// <reference types="next/image-types/global" />
