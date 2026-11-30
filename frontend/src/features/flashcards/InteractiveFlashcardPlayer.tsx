'use client';

import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  RotateCw,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  CheckCircle2,
  Brain,
  HelpCircle,
} from 'lucide-react';
import { apiFetch } from '../../features/apiClient';

export interface FlashcardItem {
  id: string;
  front: string;
  back: string;
  due_date?: string;
  repetitions?: number;
}

interface InteractiveFlashcardPlayerProps {
  cards: FlashcardItem[];
  title?: string;
  origin?: string;
}

export function InteractiveFlashcardPlayer({
  cards,
  title = 'Study Flashcards',
  origin,
}: InteractiveFlashcardPlayerProps) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [reviewedCards, setReviewedCards] = useState<Record<string, number>>({});

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space') {
        e.preventDefault();
        setIsFlipped((prev) => !prev);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlePrev();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, cards.length]);

  if (!cards || cards.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center text-text-muted space-y-3">
        <Sparkles className="w-10 h-10 text-accent/50 animate-pulse" />
        <p className="text-sm font-medium text-text">No flashcards found in this deck.</p>
        <p className="text-xs">Create flashcards from chat or manual content in the Create menu.</p>
      </div>
    );
  }

  const currentCard = cards[currentIndex];
  const total = cards.length;

  const handleNext = () => {
    setIsFlipped(false);
    setCurrentIndex((prev) => Math.min(total - 1, prev + 1));
  };

  const handlePrev = () => {
    setIsFlipped(false);
    setCurrentIndex((prev) => Math.max(0, prev - 1));
  };

  const handleRate = async (quality: number) => {
    setReviewedCards((prev) => ({ ...prev, [currentCard.id]: quality }));
    try {
      if (currentCard.id && !currentCard.id.startsWith('fc-')) {
        await apiFetch(`/flashcards/${currentCard.id}/review`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ quality }),
        });
      }
    } catch {
      // offline fallback
    }

    if (currentIndex < total - 1) {
      handleNext();
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto flex flex-col space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-border">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1 rounded-md bg-accent/10 text-accent">
              <Sparkles className="w-4 h-4" />
            </span>
            <h1 className="text-lg font-bold text-text tracking-tight">{title}</h1>
          </div>
          <div className="flex items-center gap-2 mt-1 text-xs text-text-muted">
            {origin && (
              <span className="px-2 py-0.5 rounded-full bg-surface-2 border border-border text-[11px] font-medium text-text">
                {origin}
              </span>
            )}
            <span>•</span>
            <span>Card {currentIndex + 1} of {total}</span>
            <span>•</span>
            <span className="text-[11px] font-mono text-text-muted">Press Space to Flip</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => {
            setCurrentIndex(0);
            setIsFlipped(false);
            setReviewedCards({});
          }}
          className="p-2 rounded-lg border border-border bg-surface hover:bg-surface-2 text-text-muted hover:text-text transition"
          title="Restart Deck"
        >
          <RotateCcw className="w-4 h-4" />
        </button>
      </div>

      {/* Progress Bar */}
      <div className="w-full h-1.5 bg-surface-2 rounded-full overflow-hidden">
        <div
          className="h-full bg-accent transition-all duration-300"
          style={{ width: `${((currentIndex + 1) / total) * 100}%` }}
        />
      </div>

      {/* 3D Flip Card Container */}
      <div
        onClick={() => setIsFlipped(!isFlipped)}
        className="w-full min-h-[300px] cursor-pointer rounded-2xl border border-border bg-surface-2 hover:border-accent/40 transition-all duration-200 p-8 flex flex-col justify-between shadow-md relative group select-none"
      >
        <div className="flex items-center justify-between text-xs text-text-muted">
          <span className="px-2 py-0.5 rounded bg-surface border border-border font-mono uppercase tracking-wider text-[10px]">
            {isFlipped ? 'Answer / Definition' : 'Prompt / Concept'}
          </span>
          <span className="flex items-center gap-1 group-hover:text-accent transition text-[11px]">
            <RotateCw className="w-3.5 h-3.5" />
            <span>Click to flip</span>
          </span>
        </div>

        <div className="my-auto py-6 text-center">
          <p className="text-base sm:text-xl font-semibold text-text leading-relaxed">
            {isFlipped ? currentCard.back : currentCard.front}
          </p>
        </div>

        <div className="text-center text-[11px] text-text-muted">
          {isFlipped ? 'How well did you recall this concept?' : 'Think of the answer, then flip'}
        </div>
      </div>

      {/* SM-2 Recall Rating Controls (Visible when flipped) */}
      {isFlipped ? (
        <div className="p-4 rounded-xl border border-border bg-surface-2 space-y-2 animate-in fade-in">
          <div className="text-xs font-semibold text-text text-center mb-2">
            Rate your recall to schedule spaced repetition:
          </div>
          <div className="grid grid-cols-4 gap-2">
            <button
              type="button"
              onClick={() => handleRate(1)}
              className="py-2 px-3 rounded-lg border border-rose-500/30 bg-rose-950/20 hover:bg-rose-950/40 text-rose-300 text-xs font-medium transition text-center"
            >
              Again (1)
            </button>
            <button
              type="button"
              onClick={() => handleRate(2)}
              className="py-2 px-3 rounded-lg border border-amber-500/30 bg-amber-950/20 hover:bg-amber-950/40 text-amber-300 text-xs font-medium transition text-center"
            >
              Hard (2)
            </button>
            <button
              type="button"
              onClick={() => handleRate(4)}
              className="py-2 px-3 rounded-lg border border-emerald-500/30 bg-emerald-950/20 hover:bg-emerald-950/40 text-emerald-300 text-xs font-medium transition text-center"
            >
              Good (4)
            </button>
            <button
              type="button"
              onClick={() => handleRate(5)}
              className="py-2 px-3 rounded-lg border border-sky-500/30 bg-sky-950/20 hover:bg-sky-950/40 text-sky-300 text-xs font-medium transition text-center"
            >
              Easy (5)
            </button>
          </div>
        </div>
      ) : (
        <div className="flex items-center justify-between">
          <button
            type="button"
            disabled={currentIndex === 0}
            onClick={handlePrev}
            className="px-4 py-2 rounded-lg border border-border bg-surface hover:bg-surface-3 text-xs font-medium text-text disabled:opacity-40 flex items-center gap-1.5 transition"
          >
            <ChevronLeft className="w-4 h-4" />
            <span>Previous</span>
          </button>

          <button
            type="button"
            onClick={() => setIsFlipped(true)}
            className="px-5 py-2 rounded-lg bg-accent text-accent-contrast text-xs font-semibold hover:brightness-110 flex items-center gap-1.5 transition shadow-sm"
          >
            <RotateCw className="w-3.5 h-3.5" />
            <span>Show Answer</span>
          </button>

          <button
            type="button"
            disabled={currentIndex === total - 1}
            onClick={handleNext}
            className="px-4 py-2 rounded-lg border border-border bg-surface hover:bg-surface-3 text-xs font-medium text-text disabled:opacity-40 flex items-center gap-1.5 transition"
          >
            <span>Next</span>
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}
