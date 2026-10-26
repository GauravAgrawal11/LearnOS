"use client";

import React, { useEffect, useState } from "react";
import {
  Layers,
  Plus,
  RotateCcw,
  Sparkles,
  CheckCircle2,
  Calendar,
  Clock,
  ArrowRight,
  RefreshCw,
  HelpCircle,
} from "lucide-react";
import { apiFetch } from "../apiClient";

export interface FlashcardItem {
  id: string;
  project_id: string;
  resource_id?: string | null;
  front: string;
  back: string;
  created_at: string;
}

export interface FlashcardReviewResult {
  flashcard_id: string;
  quality: number;
  next_due_date: string;
  interval_days: number;
  repetitions: number;
  ease_factor: number;
}

interface FlashcardsViewProps {
  projectId: string;
  projectName: string;
}

export default function FlashcardsView({ projectId, projectName }: FlashcardsViewProps) {
  const [cards, setCards] = useState<FlashcardItem[]>([]);
  const [dueCards, setDueCards] = useState<FlashcardItem[]>([]);
  const [currentCardIndex, setCurrentCardIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);

  // Generate Modal
  const [showGenModal, setShowGenModal] = useState(false);
  const [topic, setTopic] = useState("");
  const [numCards, setNumCards] = useState(5);
  const [isGenerating, setIsGenerating] = useState(false);

  // Manual Add Modal
  const [showAddModal, setShowAddModal] = useState(false);
  const [manualFront, setManualFront] = useState("");
  const [manualBack, setManualBack] = useState("");
  const [isAdding, setIsAdding] = useState(false);

  const fetchCards = async () => {
    try {
      const [allCards, due] = await Promise.all([
        apiFetch<FlashcardItem[]>(`/projects/${projectId}/flashcards`),
        apiFetch<FlashcardItem[]>(`/projects/${projectId}/flashcards/due`),
      ]);
      setCards(allCards);
      setDueCards(due);
      setCurrentCardIndex(0);
      setIsFlipped(false);
    } catch (err: any) {
      console.error("Failed to load flashcards:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCards();
  }, [projectId]);

  // Review deck: prioritize due cards, fallback to all cards
  const reviewDeck = dueCards.length > 0 ? dueCards : cards;
  const activeCard = reviewDeck[currentCardIndex];

  const handleRatingSubmit = async (rating: number) => {
    if (!activeCard) return;
    try {
      const res = await apiFetch<FlashcardReviewResult>(`/flashcards/${activeCard.id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quality: rating }),
      });

      const nextDays = res.interval_days;
      setReviewMessage(`Card scheduled for review in ${nextDays} ${nextDays === 1 ? "day" : "days"} (Ease: ${res.ease_factor})`);
      setTimeout(() => setReviewMessage(null), 3000);

      setIsFlipped(false);
      if (currentCardIndex + 1 < reviewDeck.length) {
        setCurrentCardIndex(currentCardIndex + 1);
      } else {
        // Deck complete, refresh status
        await fetchCards();
      }
    } catch (err: any) {
      alert(`Review submission failed: ${err.message}`);
    }
  };

  const handleGenerateCards = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsGenerating(true);
    try {
      await apiFetch(`/projects/${projectId}/flashcards/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: topic.trim() || undefined,
          num_cards: numCards,
        }),
      });
      setShowGenModal(false);
      setTopic("");
      await fetchCards();
    } catch (err: any) {
      alert(`Generation failed: ${err.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const handleAddManualCard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualFront.trim() || !manualBack.trim()) return;
    setIsAdding(true);
    try {
      await apiFetch(`/projects/${projectId}/flashcards`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          front: manualFront.trim(),
          back: manualBack.trim(),
        }),
      });
      setShowAddModal(false);
      setManualFront("");
      setManualBack("");
      await fetchCards();
    } catch (err: any) {
      alert(`Add card failed: ${err.message}`);
    } finally {
      setIsAdding(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner & Stats */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Spaced Repetition Flashcards
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Retain critical concepts in <span className="font-semibold text-slate-800 dark:text-slate-200">{projectName}</span> using SuperMemo SM-2 optimal recall intervals.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 text-slate-700 dark:text-slate-300 text-xs font-semibold rounded-lg shadow-sm transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> Manual Card
          </button>
          <button
            onClick={() => setShowGenModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5" /> Generate from Sources
          </button>
        </div>
      </div>

      {/* Review Interval Toast */}
      {reviewMessage && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300 text-xs flex items-center gap-2 shadow-sm animate-in fade-in">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
          <span>{reviewMessage}</span>
        </div>
      )}

      {/* Status Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-xs text-slate-500 dark:text-slate-400">Due for Review Today</span>
            <p className="text-xl font-bold text-amber-600 dark:text-amber-400 mt-0.5">
              {dueCards.length}
            </p>
          </div>
          <Clock className="w-5 h-5 text-amber-500 opacity-60" />
        </div>

        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-xs text-slate-500 dark:text-slate-400">Total Deck Size</span>
            <p className="text-xl font-bold text-slate-900 dark:text-slate-100 mt-0.5">
              {cards.length}
            </p>
          </div>
          <Layers className="w-5 h-5 text-indigo-500 opacity-60" />
        </div>

        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between col-span-2 sm:col-span-1">
          <div>
            <span className="text-xs text-slate-500 dark:text-slate-400">Spaced Engine</span>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mt-0.5">
              SuperMemo SM-2
            </p>
          </div>
          <Calendar className="w-5 h-5 text-emerald-500 opacity-60" />
        </div>
      </div>

      {/* Interactive 3D Card Stage */}
      {loading ? (
        <div className="text-center py-16 text-slate-400">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-amber-500" />
          <p className="text-xs">Loading flashcards...</p>
        </div>
      ) : reviewDeck.length === 0 ? (
        <div className="text-center py-16 px-4 bg-white dark:bg-slate-900 rounded-2xl border border-dashed border-slate-300 dark:border-slate-800">
          <Layers className="w-10 h-10 text-amber-400 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">Deck is Complete!</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto mt-1 mb-5">
            No cards are due for review right now. Generate new cards from your lecture transcripts or add custom terms.
          </p>
          <button
            onClick={() => setShowGenModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
          >
            <Sparkles className="w-4 h-4" /> Generate Flashcards
          </button>
        </div>
      ) : activeCard ? (
        <div className="max-w-2xl mx-auto space-y-6">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 px-2">
            <span>
              Card {currentCardIndex + 1} of {reviewDeck.length}
            </span>
            <span>Click card to reveal answer</span>
          </div>

          {/* Flashcard Box */}
          <div
            onClick={() => setIsFlipped(!isFlipped)}
            className="min-h-[260px] p-8 rounded-3xl bg-white dark:bg-slate-900 border-2 border-slate-200 dark:border-slate-800 hover:border-amber-400 dark:hover:border-amber-500 shadow-md transition-all cursor-pointer flex flex-col justify-between select-none relative overflow-hidden"
          >
            <div className="flex items-center justify-between text-xs font-semibold tracking-wider uppercase text-amber-600 dark:text-amber-400">
              <span>{isFlipped ? "Answer / Back" : "Question / Front"}</span>
              <RotateCcw className="w-4 h-4 text-slate-400" />
            </div>

            <div className="my-auto py-4 text-center">
              <h3 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-slate-100 leading-relaxed">
                {isFlipped ? activeCard.back : activeCard.front}
              </h3>
            </div>

            <div className="text-center text-[11px] text-slate-400">
              {isFlipped ? "Rate your recall ease below to update schedule" : "Tap anywhere to flip card"}
            </div>
          </div>

          {/* SM-2 Recall Rating Scale */}
          {isFlipped ? (
            <div className="space-y-2">
              <span className="block text-center text-xs font-semibold text-slate-700 dark:text-slate-300">
                Rate Recall Quality (SM-2 Algorithm):
              </span>
              <div className="grid grid-cols-6 gap-2">
                {[
                  { rating: 0, label: "0: Blackout", color: "hover:bg-rose-100 dark:hover:bg-rose-950 text-rose-700" },
                  { rating: 1, label: "1: Incorrect", color: "hover:bg-rose-100 dark:hover:bg-rose-950 text-rose-600" },
                  { rating: 2, label: "2: Hard", color: "hover:bg-amber-100 dark:hover:bg-amber-950 text-amber-700" },
                  { rating: 3, label: "3: Difficult", color: "hover:bg-yellow-100 dark:hover:bg-yellow-950 text-yellow-700" },
                  { rating: 4, label: "4: Good", color: "hover:bg-blue-100 dark:hover:bg-blue-950 text-blue-700" },
                  { rating: 5, label: "5: Perfect", color: "hover:bg-emerald-100 dark:hover:bg-emerald-950 text-emerald-700" },
                ].map((btn) => (
                  <button
                    key={btn.rating}
                    onClick={() => handleRatingSubmit(btn.rating)}
                    className={`py-2 px-1 rounded-xl text-center border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-bold transition-all shadow-sm ${btn.color}`}
                  >
                    {btn.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex justify-center">
              <button
                onClick={() => setIsFlipped(true)}
                className="px-6 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold shadow-sm transition-colors flex items-center gap-2"
              >
                <RotateCcw className="w-4 h-4" /> Reveal Answer
              </button>
            </div>
          )}
        </div>
      ) : null}

      {/* Generate Flashcards Modal */}
      {showGenModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-2 mb-2 text-amber-600 dark:text-amber-400">
              <Sparkles className="w-5 h-5" />
              <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">Generate High-Yield Flashcards</h3>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
              Synthesizes question-answer pairs with source citations from your materials.
            </p>

            <form onSubmit={handleGenerateCards} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Focus Topic (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Key definitions, formulas, historic dates"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Number of Cards
                </label>
                <select
                  value={numCards}
                  onChange={(e) => setNumCards(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-amber-500"
                >
                  <option value={3}>3 Cards</option>
                  <option value={5}>5 Cards</option>
                  <option value={10}>10 Cards</option>
                </select>
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowGenModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isGenerating}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors flex items-center gap-1.5"
                >
                  {isGenerating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                  {isGenerating ? "Synthesizing..." : "Generate Cards"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Manual Add Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 dark:border-slate-800">
            <h3 className="text-base font-bold text-slate-900 dark:text-slate-100 mb-4">Add Custom Flashcard</h3>
            <form onSubmit={handleAddManualCard} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Front (Prompt / Term) *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. What is the loss function of Logistic Regression?"
                  value={manualFront}
                  onChange={(e) => setManualFront(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Back (Answer / Definition) *
                </label>
                <textarea
                  rows={3}
                  required
                  placeholder="e.g. Binary Cross-Entropy Loss (Log Loss)."
                  value={manualBack}
                  onChange={(e) => setManualBack(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isAdding || !manualFront.trim() || !manualBack.trim()}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors"
                >
                  {isAdding ? "Saving..." : "Add Flashcard"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
