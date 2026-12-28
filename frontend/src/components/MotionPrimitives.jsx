import { useEffect, useRef, useState } from 'react';
import {
  AnimatePresence,
  MotionConfig,
  animate,
  motion,
  useInView,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useTransform,
} from 'motion/react';

export const EXPO = [0.16, 1, 0.3, 1];
export const IN_OUT = [0.65, 0, 0.35, 1];
export const CALM = [0.22, 1, 0.36, 1];

export { AnimatePresence, MotionConfig, motion };

export function ScrollProgressBar() {
  const { scrollYProgress } = useScroll();
  return (
    <motion.div
      className="scroll-progress"
      style={{ scaleX: scrollYProgress }}
      aria-hidden="true"
    />
  );
}

export function RiseHeading({ as: Element = 'h2', children, immediate = false, className = '', ...props }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, amount: 'some' });
  const reducedMotion = useReducedMotion();
  const words = String(children).split(/(\s+)/);
  const active = immediate || inView;

  return (
    <Element ref={ref} className={className} {...props}>
      {words.map((word, index) => {
        if (!word.trim()) return word;
        return (
          <span className="rise-word-mask" key={`${word}-${index}`}>
            <motion.span
              className="rise-word"
              initial={false}
              animate={
                reducedMotion || !active
                  ? { y: 0 }
                  : { y: [22, 0] }
              }
              transition={{ duration: immediate ? 0.72 : 0.58, delay: immediate ? index * 0.045 : index * 0.025, ease: EXPO }}
            >
              {word}
            </motion.span>
          </span>
        );
      })}
    </Element>
  );
}

export function FadeInText({ as: Element = 'p', children, className = '', delay = 0, ...props }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, amount: 'some' });
  const reducedMotion = useReducedMotion();
  const MotionElement = motion[Element];

  return (
    <MotionElement
      ref={ref}
      className={className}
      initial={false}
      animate={inView && !reducedMotion ? { opacity: [0.3, 1], y: [10, 0] } : { opacity: 1, y: 0 }}
      transition={{ duration: 0.58, delay, ease: CALM }}
      {...props}
    >
      {children}
    </MotionElement>
  );
}

export function RevealCard({ as: Element = 'div', children, className = '', index = 0, ...props }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, amount: 'some' });
  const reducedMotion = useReducedMotion();
  const delay = Math.min(Math.max(index, 0), 5) * 0.065;
  const MotionElement = motion[Element];

  return (
    <MotionElement
      ref={ref}
      className={className}
      initial={false}
      animate={inView && !reducedMotion ? { opacity: [0.35, 1], y: [16, 0] } : { opacity: 1, y: 0 }}
      transition={{ duration: 0.62, delay, ease: CALM }}
      {...props}
    >
      {children}
    </MotionElement>
  );
}

export function AnimatedCount({ value, suffix = '', duration = 1.15, className = '' }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, amount: 'some' });
  const reducedMotion = useReducedMotion();
  const numericValue = typeof value === 'number' ? value : Number.parseFloat(String(value).replace(/[^\d.-]/g, '')) || 0;
  const numericSuffix = typeof value === 'string' ? String(value).replace(/^[^\d.-]*[\d.-]+/, '') : suffix;
  const count = useMotionValue(0);
  const rounded = useTransform(count, (latest) => {
    const formatted = Number.isInteger(numericValue) ? Math.round(latest) : latest.toFixed(1);
    return `${formatted}${numericSuffix}`;
  });
  const [displayValue, setDisplayValue] = useState(`0${numericSuffix}`);

  useEffect(() => rounded.on('change', setDisplayValue), [rounded]);
  useEffect(() => {
    if (!inView) return undefined;
    if (reducedMotion) {
      count.set(numericValue);
      return undefined;
    }
    const controls = animate(count, numericValue, { duration, ease: EXPO });
    return () => controls.stop();
  }, [count, duration, inView, numericValue, reducedMotion]);

  return (
    <span ref={ref} className={className}>
      <span aria-hidden="true">{inView && reducedMotion ? `${numericValue}${numericSuffix}` : displayValue}</span>
      <span className="sr-only">{`${value}${suffix}`}</span>
    </span>
  );
}

export function SlidingSegmented({ options, value, onChange, label }) {
  const buttonsRef = useRef([]);
  const selectedIndex = options.findIndex((option) => (typeof option === 'string' ? option : option.value) === value);
  const activeIndex = Math.max(selectedIndex, 0);

  const selectAt = (index) => {
    const next = options[(index + options.length) % options.length];
    onChange(typeof next === 'string' ? next : next.value);
  };
  const onKeyDown = (event) => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const nextIndex = event.key === 'Home'
      ? 0
      : event.key === 'End'
        ? options.length - 1
        : (activeIndex + (event.key === 'ArrowRight' ? 1 : -1) + options.length) % options.length;
    selectAt(nextIndex);
    buttonsRef.current[nextIndex]?.focus();
  };

  return (
    <div
      className="sliding-segmented"
      role="tablist"
      aria-label={label}
      onKeyDown={onKeyDown}
      style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}
    >
      <motion.span
        className="segmented-pill"
        initial={false}
        animate={{ x: `${activeIndex * 100}%` }}
        style={{ width: `calc((100% - 6px) / ${options.length})` }}
        transition={{ duration: 0.32, ease: EXPO }}
        aria-hidden="true"
      />
      {options.map((option, index) => {
        const optionValue = typeof option === 'string' ? option : option.value;
        const optionLabel = typeof option === 'string' ? option : option.label;
        return (
          <button
            ref={(element) => { buttonsRef.current[index] = element; }}
            key={optionValue}
            type="button"
            style={{ gridColumn: index + 1, gridRow: 1 }}
            role="tab"
            aria-selected={value === optionValue}
            tabIndex={value === optionValue ? 0 : -1}
            onClick={() => selectAt(index)}
          >
            {optionLabel}
          </button>
        );
      })}
    </div>
  );
}
