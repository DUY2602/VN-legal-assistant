import { useLayoutEffect, useState } from 'react';

/**
 * Measures the active button inside a relative segmented-tab container
 * and returns inline style for a smooth horizontal sliding pill indicator.
 */
export function useSlidingPill(containerRef, activeKey, layoutKey = '') {
  const [style, setStyle] = useState({ opacity: 0, width: 0, transform: 'translateX(0px)' });

  useLayoutEffect(() => {
    const root = containerRef.current;
    if (!root) return;
    const btn = root.querySelector(`[data-tab-key="${activeKey}"]`);
    if (!btn) {
      setStyle((s) => ({ ...s, opacity: 0 }));
      return;
    }
    setStyle({
      opacity: 1,
      width: btn.offsetWidth,
      transform: `translateX(${btn.offsetLeft}px)`,
    });
  }, [containerRef, activeKey, layoutKey]);

  return style;
}
