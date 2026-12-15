/**
 * Original Flat Architectural Pro-Audio Hardware Emblems
 * Inspired by Shiro Kou's Notion rack-plate motifs & classic studio hardware:
 * - Credit: Classic Analog VU Meter
 * - Mixing: Stepped Dual-Concentric Console Rotary Knob
 * - Mastering: Precision Knurled Stepped Mastering Attenuator Dial
 *
 * 100% original geometric vector artwork — flat, clean, zero 3D gradients.
 */

export const ICONS = {
  /** Classic Analog VU Meter (for My Credit / 瀏覽完整作品牆) */
  credit: `
    <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <rect x="4" y="10" width="40" height="28" rx="2.5" />
      <rect x="7.5" y="13.5" width="33" height="17.5" rx="1" stroke-width="1.2" opacity="0.85" />
      <!-- Scale arc -->
      <path d="M12.5 26.5 A13.5 13.5 0 0 1 35.5 26.5" stroke-width="1.2" opacity="0.55" />
      <!-- +0 to +3dB arc segment -->
      <path d="M29.8 18.4 A13.5 13.5 0 0 1 35.5 26.5" stroke="currentColor" stroke-width="2.1" />
      <!-- Precision scale ticks -->
      <line x1="14" y1="23.5" x2="15.6" y2="24.6" stroke-width="1.2" />
      <line x1="17.5" y1="20" x2="18.7" y2="21.5" stroke-width="1.2" />
      <line x1="21.5" y1="17.8" x2="22.1" y2="19.6" stroke-width="1.2" />
      <line x1="25.5" y1="17.3" x2="25.4" y2="19.2" stroke-width="1.2" />
      <line x1="29.4" y1="18.3" x2="28.6" y2="20" stroke-width="1.2" />
      <line x1="33" y1="21" x2="31.6" y2="22.3" stroke-width="1.2" />
      <!-- VU Needle -->
      <line x1="24" y1="30.5" x2="30.2" y2="18.2" stroke-width="1.7" />
      <circle cx="24" cy="30.5" r="1.4" fill="currentColor" stroke="none" />
      <!-- Zero adjust screw -->
      <circle cx="24" cy="34.4" r="1.6" stroke-width="1.2" />
      <line x1="23" y1="35.2" x2="25" y2="33.6" stroke-width="1" />
    </svg>
  `,

  /** Classic Stepped Console Rotary Knob (for Mix With Me / 找我混音) */
  mixing: `
    <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <!-- Outer stepped indicator dots (270-degree sweep) -->
      <circle cx="11.5" cy="36.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="8" cy="30.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="7" cy="23.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="8.5" cy="16.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="12.5" cy="11" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="18" cy="7.8" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="24" cy="6.8" r="1.25" fill="currentColor" stroke="none" />
      <circle cx="30" cy="7.8" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="35.5" cy="11" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="39.5" cy="16.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="41" cy="23.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="40" cy="30.5" r="1.15" fill="currentColor" stroke="none" />
      <circle cx="36.5" cy="36.5" r="1.15" fill="currentColor" stroke="none" />
      <!-- Outer metallic ring -->
      <circle cx="24" cy="24" r="12.8" stroke-width="1.5" />
      <!-- Iconic winged bar / Marconi knob bridge angled at 45 deg -->
      <path d="M14.2 31.2 L16.8 33.8 L21.4 29.2 A6.8 6.8 0 0 0 29.2 21.4 L33.8 16.8 L31.2 14.2 L26.6 18.8 A6.8 6.8 0 0 0 18.8 26.6 Z" stroke-width="1.5" />
      <!-- Inner cap circle -->
      <circle cx="24" cy="24" r="5.6" stroke-width="1.4" />
      <!-- Pointer indicator line -->
      <line x1="28.3" y1="19.7" x2="32.2" y2="15.8" stroke-width="2" />
    </svg>
  `,

  /** Precision Stepped Mastering Attenuator Dial (for Online Mastering / 線上母帶) */
  mastering: `
    <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <!-- Precision outer stepped scale ring -->
      <circle cx="24" cy="24" r="18.2" stroke-width="1.1" stroke-dasharray="1.4 4.3" />
      <circle cx="24" cy="24" r="15.2" stroke-width="1.4" />
      <!-- Fluted / knurled mastering gear ring -->
      <path d="M24 11.2 L25.8 11.4 L26.5 13 L29.2 13.7 L30.7 12.6 L32.2 13.7 L32 15.5 L34 17.5 L35.8 17.3 L36.9 18.8 L35.8 20.3 L36.5 23 L38.1 23.7 L38.1 25.5 L36.4 26.2 L35.5 28.8 L36.6 30.3 L35.5 31.8 L33.7 31.6 L31.7 33.6 L31.9 35.4 L30.4 36.5 L28.9 35.4 L26.2 36.1 L25.5 37.7 L23.7 37.7 L23 36 L20.4 35.1 L18.9 36.2 L17.4 35.1 L17.6 33.3 L15.6 31.3 L13.8 31.5 L12.7 30 L13.8 28.5 L13.1 25.8 L11.5 25.1 L11.5 23.3 L13.2 22.6 L14.1 20 L13 18.5 L14.1 17 L15.9 17.2 L17.9 15.2 L17.7 13.4 L19.2 12.3 L20.7 13.4 L23.3 12.7 Z" stroke-width="1.35" />
      <!-- Precision inner dial face -->
      <circle cx="24" cy="24" r="8.2" stroke-width="1.5" />
      <!-- Calibrated pointer index line -->
      <line x1="29.8" y1="18.2" x2="34.6" y2="13.4" stroke-width="2" />
    </svg>
  `,

  /** Original Fine-Art International Award Festival Laurel Wreath Branch (Left; mirror for right) */
  laurelBranch: `
    <svg viewBox="0 0 52 104" fill="currentColor" aria-hidden="true">
      <path d="M37.6 97.4 L34.4 95.0 L31.4 92.4 L28.6 89.4 L26.1 86.2 L23.8 82.8 L21.8 79.2 L20.0 75.5 L18.6 71.6 L17.5 67.5 L16.7 63.4 L16.2 59.2 L16.0 55.0 L16.2 50.8 L16.7 46.6 L17.5 42.5 L18.6 38.4 L20.0 34.5 L21.8 30.8 L23.8 27.2 L26.1 23.8 L28.6 20.6 L31.4 17.6 L34.4 15.0 L37.6 12.6" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" />
      <path d="M36.1 13.6 C38.3 8.9 43.2 5.8 47.6 4.7 C45.8 9.0 41.4 13.2 36.1 13.6 Z" />
      <path d="M29.6 90.5 C24.3 91.6 18.6 89.4 14.9 86.5 C19.7 85.1 26.0 86.1 29.6 90.5 Z" />
      <path d="M27.6 88.1 C23.6 84.1 23.4 78.4 25.3 74.0 C27.6 77.8 29.0 83.6 27.6 88.1 Z" />
      <path d="M23.7 82.7 C17.7 82.7 11.9 79.1 8.5 75.1 C14.0 74.6 20.7 77.1 23.7 82.7 Z" />
      <path d="M22.1 79.9 C18.7 74.6 19.7 68.3 22.7 64.0 C24.4 68.6 24.7 75.3 22.1 79.9 Z" />
      <path d="M19.4 73.8 C13.0 72.5 7.6 67.5 4.9 62.6 C10.8 63.2 17.4 67.2 19.4 73.8 Z" />
      <path d="M18.3 70.7 C15.8 64.4 18.2 58.0 22.2 54.0 C23.1 59.2 22.0 66.3 18.3 70.7 Z" />
      <path d="M16.8 64.1 C10.5 61.5 6.0 55.4 4.2 49.9 C10.1 51.6 16.0 57.0 16.8 64.1 Z" />
      <path d="M16.3 60.9 C15.0 53.9 18.7 47.8 23.5 44.5 C23.4 50.0 20.9 57.1 16.3 60.9 Z" />
      <path d="M16.0 54.0 C10.3 50.3 6.9 43.4 6.1 37.5 C11.7 40.4 16.6 46.8 16.0 54.0 Z" />
      <path d="M16.2 50.8 C16.1 43.6 20.9 38.2 26.3 35.9 C25.3 41.3 21.4 47.8 16.2 50.8 Z" />
      <path d="M17.1 44.0 C12.3 39.4 10.3 32.0 10.6 26.2 C15.5 30.0 19.0 37.1 17.1 44.0 Z" />
      <path d="M17.9 40.8 C19.1 33.9 24.8 29.6 30.5 28.3 C28.4 33.3 23.5 39.0 17.9 40.8 Z" />
      <path d="M20.1 34.4 C16.4 29.2 15.8 22.0 17.2 16.6 C21.0 21.0 23.1 28.3 20.1 34.4 Z" />
      <path d="M21.4 31.5 C23.8 25.2 29.9 22.2 35.5 22.0 C32.6 26.4 27.0 30.8 21.4 31.5 Z" />
      <path d="M24.8 25.6 C22.3 20.3 23.1 13.6 25.3 9.0 C28.0 13.7 28.6 20.7 24.8 25.6 Z" />
      <path d="M26.6 23.1 C29.9 17.8 36.0 16.2 41.0 17.0 C37.7 20.5 31.8 23.4 26.6 23.1 Z" />
      <path d="M31.0 18.1 C29.8 13.0 31.6 7.4 34.3 3.7 C35.9 8.3 35.1 14.5 31.0 18.1 Z" />
      <path d="M33.2 16.0 C37.0 12.0 42.6 11.7 46.8 13.3 C43.3 15.7 37.7 17.2 33.2 16.0 Z" />
    </svg>
  `,
};
