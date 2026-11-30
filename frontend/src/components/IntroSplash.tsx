'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';

interface IntroSplashProps {
  onComplete?: () => void;
}

export function IntroSplash({ onComplete }: IntroSplashProps) {
  const [phase, setPhase] = useState<'idle' | 'loading' | 'playing' | 'ending' | 'done'>('idle');
  const [progress, setProgress] = useState(0);
  const [isMuted, setIsMuted] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [showPosterPlay, setShowPosterPlay] = useState(false);

  const videoRef = useRef<HTMLVideoElement>(null);
  const startupTimerRef = useRef<NodeJS.Timeout | null>(null);
  const hardCeilingRef = useRef<NodeJS.Timeout | null>(null);
  const unmountedRef = useRef(false);

  const dismissIntro = useCallback(() => {
    if (phase === 'ending' || phase === 'done') return;
    setPhase('ending');

    if (startupTimerRef.current) clearTimeout(startupTimerRef.current);
    if (hardCeilingRef.current) clearTimeout(hardCeilingRef.current);

    // Save session flag
    try {
      sessionStorage.setItem('learnos_intro_seen', 'true');
    } catch {
      // ignore
    }

    // Remove pending flag from html
    if (typeof document !== 'undefined') {
      document.documentElement.removeAttribute('data-intro');
    }

    setTimeout(() => {
      if (!unmountedRef.current) {
        setPhase('done');
        onComplete?.();
        // Shift focus to main heading or composer
        const focusTarget = document.querySelector<HTMLElement>('main, h1, [role="main"], textarea');
        focusTarget?.focus?.();
      }
    }, 400);
  }, [phase, onComplete]);

  // Check frequency & reduced motion on mount
  useEffect(() => {
    unmountedRef.current = false;

    // Check frequency setting
    let freq = 'session';
    try {
      freq = localStorage.getItem('learnos_intro_frequency') || 'session';
    } catch {
      // ignore
    }

    if (freq === 'never') {
      document.documentElement.removeAttribute('data-intro');
      setPhase('done');
      onComplete?.();
      return;
    }

    if (freq === 'session') {
      try {
        if (sessionStorage.getItem('learnos_intro_seen') === 'true') {
          document.documentElement.removeAttribute('data-intro');
          setPhase('done');
          onComplete?.();
          return;
        }
      } catch {
        // ignore
      }
    }

    // Check reduced motion
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mq.matches) {
      setReducedMotion(true);
      setShowPosterPlay(true);
      setPhase('playing');
      const timer = setTimeout(() => {
        dismissIntro();
      }, 1500);
      return () => clearTimeout(timer);
    }

    // Load muted preference
    try {
      const savedMuted = localStorage.getItem('learnos_intro_muted');
      if (savedMuted !== null) {
        setIsMuted(savedMuted === 'true');
      }
    } catch {
      // ignore
    }

    // Prefetch background workspace data while video plays
    const prefetchData = async () => {
      try {
        fetch('http://127.0.0.1:8000/health').catch(() => {});
        fetch('http://127.0.0.1:8000/projects').catch(() => {});
      } catch {
        // ignore
      }
    };
    prefetchData();

    setPhase('loading');

    // 3s startup failsafe
    startupTimerRef.current = setTimeout(() => {
      if (phase === 'loading') {
        dismissIntro();
      }
    }, 3000);

    // 12s hard ceiling failsafe
    hardCeilingRef.current = setTimeout(() => {
      dismissIntro();
    }, 12000);

    return () => {
      unmountedRef.current = true;
      if (startupTimerRef.current) clearTimeout(startupTimerRef.current);
      if (hardCeilingRef.current) clearTimeout(hardCeilingRef.current);
    };
  }, []);

  // Keyboard listener: Esc skips
  useEffect(() => {
    if (phase === 'done') return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        dismissIntro();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [phase, dismissIntro]);

  // Global replay trigger listener
  useEffect(() => {
    const handleReplay = () => {
      setPhase('loading');
      if (videoRef.current) {
        videoRef.current.currentTime = 0;
        videoRef.current.play().catch(() => {});
      }
    };

    window.addEventListener('learnos:replay-intro', handleReplay);
    return () => window.removeEventListener('learnos:replay-intro', handleReplay);
  }, []);

  const handleTimeUpdate = () => {
    const v = videoRef.current;
    if (v && v.duration > 0) {
      setProgress((v.currentTime / v.duration) * 100);
    }
  };

  const handlePlay = () => {
    if (startupTimerRef.current) clearTimeout(startupTimerRef.current);
    setPhase('playing');
  };

  const toggleMute = () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (videoRef.current) {
      videoRef.current.muted = nextMuted;
    }
    try {
      localStorage.setItem('learnos_intro_muted', String(nextMuted));
    } catch {
      // ignore
    }
  };

  if (phase === 'done') {
    return null;
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="LearnOS intro animation"
      className={`fixed inset-0 z-[9999] flex flex-col items-center justify-center bg-black transition-opacity duration-400 select-none ${
        phase === 'ending' ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
      style={{ backgroundColor: '#000000' }}
    >
      {/* Reduced Motion fallback view */}
      {reducedMotion && showPosterPlay ? (
        <div className="relative flex flex-col items-center justify-center w-full h-full">
          <img
            src="/intro/intro-poster.webp"
            alt="LearnOS intro poster"
            className="max-h-[80vh] max-w-[90vw] object-contain rounded-lg"
            onError={(e) => {
              (e.currentTarget as HTMLImageElement).src = '/learnos_logo_hires.png';
            }}
          />
          <div className="mt-6 flex items-center gap-3">
            <button
              type="button"
              onClick={() => {
                setReducedMotion(false);
                setShowPosterPlay(false);
                videoRef.current?.play();
              }}
              className="px-4 py-2 rounded-full bg-[var(--accent)] text-[var(--accent-contrast)] font-medium text-sm hover:brightness-110 transition"
            >
              Play intro
            </button>
            <button
              type="button"
              onClick={dismissIntro}
              className="px-4 py-2 rounded-full border border-[var(--border)] text-[var(--text-muted)] hover:text-[var(--text)] text-sm transition"
            >
              Skip
            </button>
          </div>
        </div>
      ) : (
        /* Standard Video Player */
        <div className="relative w-full h-full flex items-center justify-center overflow-hidden">
          <video
            ref={videoRef}
            src="/intro/intro.mp4"
            poster="/intro/intro-poster.webp"
            autoPlay
            playsInline
            muted={isMuted}
            preload="auto"
            onTimeUpdate={handleTimeUpdate}
            onPlaying={handlePlay}
            onEnded={dismissIntro}
            onError={() => {
              // Graceful silent fallback if missing
              dismissIntro();
            }}
            className="w-full h-full object-contain pointer-events-none"
            style={{ backgroundColor: '#000000' }}
          />

          {/* Top-Right Controls: Mute & Skip */}
          <div className="absolute top-6 right-6 flex items-center gap-3 z-10">
            <button
              type="button"
              onClick={toggleMute}
              className="px-3 py-1.5 rounded-full bg-black/60 backdrop-blur-md border border-white/10 text-white/80 hover:text-white text-xs font-medium flex items-center gap-1.5 transition hover:bg-black/80"
              aria-label={isMuted ? 'Unmute intro video' : 'Mute intro video'}
            >
              {isMuted ? (
                <>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2" />
                  </svg>
                  <span>Unmute</span>
                </>
              ) : (
                <>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.536 8.464a5 5 0 010 7.072m2.828-9.9a9 9 0 010 12.728M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
                  </svg>
                  <span>Muted</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={dismissIntro}
              className="px-3.5 py-1.5 rounded-full bg-black/60 backdrop-blur-md border border-white/10 text-white/90 hover:text-white text-xs font-semibold flex items-center gap-1.5 transition hover:bg-black/80 hover:border-white/30"
            >
              <span>Skip intro</span>
              <kbd className="px-1 py-0.5 text-[10px] rounded bg-white/10 text-white/60">Esc</kbd>
            </button>
          </div>

          {/* Bottom Progress Line */}
          <div className="absolute bottom-0 left-0 right-0 h-1 bg-white/10 z-10">
            <div
              className="h-full bg-[var(--accent)] transition-all duration-100 ease-linear"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
