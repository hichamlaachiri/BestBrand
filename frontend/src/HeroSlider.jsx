import React, { useState, useEffect, useRef, useCallback } from 'react';
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';

const SLIDE_DURATION = 6000;
const VIDEO_SLIDE_DURATION = 9000;

const HERO_SLIDES = [
  {
    id: 'video-slide-1',
    type: 'video',
    video: '/hero/slider-1.mp4',
    poster: '/hero/slider-1-poster.jpg',
    title: 'NEW ARRIVAL',
    cta: { label: 'Shop Now', category: 'all' },
    showLogoCenter: false,
  },
  {
    id: 'sneakers-drop',
    type: 'image',
    image: '/hero/hero-1.jpg',
    title: 'SPEED & STYLE',
    cta: { label: 'Shop Sneakers', category: 'sneakers' },
    showLogoCenter: false,
  },
  {
    id: 'video-slide-3',
    type: 'video',
    video: '/hero/pro_remake_web_1080.mp4',
    poster: '/hero/hero-video-poster.jpg',
    title: 'BUILT TO PERFORM',
    cta: { label: 'Shop Now', category: 'all' },
    showLogoCenter: false,
  },
  {
    id: 'tracksuits-drop',
    type: 'image',
    image: '/hero/hero-3.jpg',
    title: 'NEVER MISS A DAY',
    cta: { label: 'Shop Tracksuits', category: 'tracksuits' },
    showLogoCenter: false,
  },
  {
    id: 'bestbrand-signature',
    type: 'image',
    image: '/hero/hero-4.jpg',
    title: 'BEST BRAND',
    cta: { label: 'Explore', category: 'all' },
    showLogoCenter: true,
  },
];

// Extended track: [lastSlideClone, ...HERO_SLIDES, firstSlideClone]
const TRACK_SLIDES = [
  { ...HERO_SLIDES[HERO_SLIDES.length - 1], _trackKey: 'clone-prev', _isClone: true },
  ...HERO_SLIDES.map((s) => ({ ...s, _trackKey: s.id, _isClone: false })),
  { ...HERO_SLIDES[0], _trackKey: 'clone-next', _isClone: true },
];

export default function HeroSlider({ isAdmin = false, onSelectCategory, totalProducts }) {
  const [trackIndex, setTrackIndex] = useState(1);
  const [isTransitioning, setIsTransitioning] = useState(true);
  const [isPaused, setIsPaused] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [dragOffset, setDragOffset] = useState(0);
  const [progressKey, setProgressKey] = useState(0);

  const sliderRef = useRef(null);
  const videoRefs = useRef({});
  const pointerDownRef = useRef(false);
  const startXRef = useRef(0);
  const startYRef = useRef(0);
  const startTimeRef = useRef(0);
  const dragAxisRef = useRef(null);
  const dragOffsetRef = useRef(0);
  const didDragRef = useRef(false);

  const realCount = HERO_SLIDES.length;
  const activeIndex = ((trackIndex - 1) % realCount + realCount) % realCount;
  const currentSlide = HERO_SLIDES[activeIndex];
  const currentDuration = currentSlide.type === 'video' ? VIDEO_SLIDE_DURATION : SLIDE_DURATION;

  const goToTrackIndex = useCallback((nextIdx) => {
    setIsTransitioning(true);
    setTrackIndex(nextIdx);
    setProgressKey((k) => k + 1);
  }, []);

  const goToRealSlide = useCallback((realIdx) => {
    goToTrackIndex(realIdx + 1);
  }, [goToTrackIndex]);

  const nextSlide = useCallback(() => {
    setIsTransitioning(true);
    setTrackIndex((prev) => (prev >= realCount + 1 ? realCount + 1 : prev + 1));
    setProgressKey((k) => k + 1);
  }, [realCount]);

  const prevSlide = useCallback(() => {
    setIsTransitioning(true);
    setTrackIndex((prev) => (prev <= 0 ? 0 : prev - 1));
    setProgressKey((k) => k + 1);
  }, []);

  const handleTrackTransitionEnd = () => {
    if (trackIndex === 0) {
      setIsTransitioning(false);
      setTrackIndex(realCount);
    } else if (trackIndex === realCount + 1) {
      setIsTransitioning(false);
      setTrackIndex(1);
    }
  };

  // Play video only when active and not paused (saves CPU/battery)
  useEffect(() => {
    Object.entries(videoRefs.current).forEach(([key, vid]) => {
      if (!vid) return;
      const slideIdx = TRACK_SLIDES.findIndex((s) => s._trackKey === key);
      if (slideIdx === trackIndex && !isPaused) {
        const playPromise = vid.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(() => {});
        }
      } else {
        vid.pause();
      }
    });
  }, [trackIndex, isPaused]);

  // Auto-play
  useEffect(() => {
    if (isPaused || isDragging) return;
    const timer = setTimeout(() => {
      nextSlide();
    }, currentDuration);
    return () => clearTimeout(timer);
  }, [isPaused, isDragging, trackIndex, currentDuration, nextSlide]);

  const handleCtaClick = (category, e) => {
    if (didDragRef.current) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
    onSelectCategory(category);
    const catalogEl = document.getElementById('catalog-section');
    if (catalogEl) {
      catalogEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const beginDrag = (clientX, clientY) => {
    if (trackIndex === 0) {
      setIsTransitioning(false);
      setTrackIndex(realCount);
    } else if (trackIndex === realCount + 1) {
      setIsTransitioning(false);
      setTrackIndex(1);
    }
    pointerDownRef.current = true;
    startXRef.current = clientX;
    startYRef.current = clientY;
    startTimeRef.current = Date.now();
    dragAxisRef.current = null;
    dragOffsetRef.current = 0;
    didDragRef.current = false;
  };

  const moveDrag = (clientX, clientY, preventDefaultFn) => {
    if (!pointerDownRef.current) return;
    const dx = clientX - startXRef.current;
    const dy = clientY - startYRef.current;

    if (!dragAxisRef.current) {
      if (Math.abs(dx) < 6 && Math.abs(dy) < 6) return;
      dragAxisRef.current = Math.abs(dx) >= Math.abs(dy) ? 'x' : 'y';
      if (dragAxisRef.current === 'x') {
        setIsDragging(true);
        setIsTransitioning(false);
      }
    }

    if (dragAxisRef.current === 'x') {
      if (preventDefaultFn) preventDefaultFn();
      const width = sliderRef.current?.offsetWidth || 400;
      const clamped = Math.max(-width * 0.95, Math.min(width * 0.95, dx));
      dragOffsetRef.current = clamped;
      setDragOffset(clamped);
      if (Math.abs(clamped) > 10) didDragRef.current = true;
    }
  };

  const endDrag = () => {
    if (!pointerDownRef.current) return;
    pointerDownRef.current = false;
    const dx = dragOffsetRef.current;
    const dt = Math.max(1, Date.now() - startTimeRef.current);
    const velocity = Math.abs(dx) / dt;
    const width = sliderRef.current?.offsetWidth || 400;
    const threshold = Math.min(90, width * 0.18);

    setIsDragging(false);
    setDragOffset(0);
    dragOffsetRef.current = 0;

    if (dragAxisRef.current === 'x') {
      setIsTransitioning(true);
      if (dx < -threshold || (dx < -25 && velocity > 0.35)) {
        nextSlide();
      } else if (dx > threshold || (dx > 25 && velocity > 0.35)) {
        prevSlide();
      }
    }
    dragAxisRef.current = null;
    setTimeout(() => {
      didDragRef.current = false;
    }, 60);
  };

  const handleTouchStart = (e) => {
    const t = e.touches[0];
    beginDrag(t.clientX, t.clientY);
  };
  const handleTouchMove = (e) => {
    const t = e.touches[0];
    moveDrag(t.clientX, t.clientY, null);
  };
  const handleTouchEnd = () => endDrag();

  const handleMouseDown = (e) => {
    if (e.button !== 0) return;
    if (e.target.closest('button')) return;
    beginDrag(e.clientX, e.clientY);
  };
  const handleMouseMove = (e) => {
    if (!pointerDownRef.current) return;
    moveDrag(e.clientX, e.clientY, () => e.preventDefault());
  };
  const handleMouseUp = () => endDrag();
  const handleMouseLeave = () => {
    if (pointerDownRef.current) endDrag();
  };

  return (
    <section
      ref={sliderRef}
      className={`nike-hero-slider ${isDragging ? 'is-dragging' : ''}`}
      aria-label="Featured Collections"
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
      onTouchEnd={handleTouchEnd}
      onTouchCancel={handleTouchEnd}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseLeave}
    >
      {/* Interactive Horizontal Carousel Track */}
      <div
        className={`nike-hero-track ${isTransitioning && !isDragging ? 'smooth' : ''}`}
        style={{
          transform: `translate3d(calc(${-trackIndex * 100}% + ${dragOffset}px), 0, 0)`,
        }}
        onTransitionEnd={handleTrackTransitionEnd}
      >
        {TRACK_SLIDES.map((slide, idx) => {
          const isCurrent = idx === trackIndex;
          return (
            <div
              key={slide._trackKey}
              className={`nike-hero-slide-item ${isCurrent ? 'active' : ''}`}
              aria-hidden={!isCurrent}
            >
              {slide.type === 'video' ? (
                <video
                  ref={(el) => { videoRefs.current[slide._trackKey] = el; }}
                  src={slide.video}
                  poster={slide.poster}
                  className="nike-hero-video"
                  autoPlay={!slide._isClone}
                  muted
                  loop
                  playsInline
                  preload={slide._isClone ? 'none' : 'metadata'}
                />
              ) : (
                <img
                  src={slide.image}
                  alt={slide.title}
                  className="nike-hero-img"
                  draggable={false}
                  loading={idx <= 2 ? 'eager' : 'lazy'}
                  decoding="async"
                />
              )}
              <div className="nike-hero-gradient" />

              {/* Minimal Editorial Overlay: Clean Title + 1 CTA */}
              <div className="nike-hero-content">
                {slide.showLogoCenter && (
                  <img
                    src="/logo.jpg"
                    alt="BEST BRAND Official Emblem"
                    className="nike-hero-center-logo"
                    draggable={false}
                  />
                )}
                <h2 className="title-athletic nike-hero-title">{slide.title}</h2>
                <div className="nike-hero-actions">
                  <button
                    type="button"
                    className="nike-btn-white"
                    onClick={(e) => handleCtaClick(slide.cta.category, e)}
                  >
                    {slide.cta.label}
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Top-Left Store Stock Badge: Admin Only */}
      {isAdmin && (
        <div className="nike-hero-crest">
          <img src="/logo.jpg" alt="BEST BRAND" className="nike-hero-crest-img" draggable={false} />
          <div className="nike-hero-crest-meta">
            <span className="nike-hero-crest-name">BEST BRAND ADMIN</span>
            <span className="nike-hero-crest-live">
              <span className="nike-live-dot" /> {totalProducts > 0 ? `${totalProducts} MODÈLES EN STOCK` : 'OFFICIAL STORE'}
            </span>
          </div>
        </div>
      )}

      {/* Desktop Left / Right Navigation Arrows */}
      <button
        type="button"
        className="nike-hero-arrow nike-hero-arrow-prev"
        onClick={prevSlide}
        aria-label="Slide précédent"
      >
        <ChevronLeft size={22} />
      </button>
      <button
        type="button"
        className="nike-hero-arrow nike-hero-arrow-next"
        onClick={nextSlide}
        aria-label="Slide suivant"
      >
        <ChevronRight size={22} />
      </button>

      {/* Bottom Controls: Nike-style Dot Indicators + Circular Pause/Play Ring */}
      <div className="nike-hero-bottom-bar">
        <div className="nike-hero-dots" role="tablist" aria-label="Slides">
          {HERO_SLIDES.map((slide, idx) => (
            <button
              key={slide.id}
              type="button"
              role="tab"
              aria-selected={idx === activeIndex}
              aria-label={`Aller au slide ${idx + 1}: ${slide.title}`}
              className={`nike-hero-dot ${idx === activeIndex ? 'active' : ''}`}
              onClick={() => goToRealSlide(idx)}
            />
          ))}
        </div>

        <button
          type="button"
          className="nike-hero-pause-btn"
          onClick={() => setIsPaused((p) => !p)}
          aria-label={isPaused ? 'Reprendre le diaporama' : 'Mettre en pause le diaporama'}
          title={isPaused ? 'Play' : 'Pause'}
        >
          <svg className="nike-pause-ring" viewBox="0 0 40 40">
            <circle className="nike-pause-ring-bg" cx="20" cy="20" r="18" />
            {!isPaused && !isDragging && (
              <circle
                key={progressKey}
                className="nike-pause-ring-fill"
                cx="20"
                cy="20"
                r="18"
                style={{ animationDuration: `${currentDuration}ms` }}
              />
            )}
          </svg>
          <span className="nike-pause-icon">
            {isPaused ? <Play size={14} fill="currentColor" /> : <Pause size={14} fill="currentColor" />}
          </span>
        </button>
      </div>
    </section>
  );
}
