"use client";

import React, { useEffect, useRef, useState } from "react";
import Image from "next/image";
import { Volume2, VolumeX, ArrowRight, Sparkles, RotateCcw, ShieldCheck, Cpu } from "lucide-react";

interface IntroAnimationModalProps {
  forceShow?: boolean;
  onClose?: () => void;
}

export function IntroAnimationModal({ forceShow = false, onClose }: IntroAnimationModalProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [isExiting, setIsExiting] = useState(false);
  const [isMuted, setIsMuted] = useState(true);
  const [progress, setProgress] = useState(0);
  const [isVideoEnded, setIsVideoEnded] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (forceShow) {
      setIsOpen(true);
      setIsExiting(false);
      setIsVideoEnded(false);
      return;
    }
    const hasSeen = sessionStorage.getItem("learnos_intro_seen");
    if (!hasSeen) {
      setIsOpen(true);
      sessionStorage.setItem("learnos_intro_seen", "true");
    }
  }, [forceShow]);

  // Keyboard shortcut: Press Escape or Space or Enter to enter workspace
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" || e.key === "Enter") {
        e.preventDefault();
        handleDismiss();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen]);

  const handleDismiss = () => {
    setIsExiting(true);
    setTimeout(() => {
      setIsOpen(false);
      setIsExiting(false);
      if (videoRef.current) {
        videoRef.current.pause();
      }
      if (onClose) onClose();
    }, 450);
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      const p = (videoRef.current.currentTime / (videoRef.current.duration || 1)) * 100;
      setProgress(p);
    }
  };

  const handleEnded = () => {
    setIsVideoEnded(true);
  };

  const handleReplay = () => {
    if (videoRef.current) {
      videoRef.current.currentTime = 0;
      videoRef.current.play();
      setIsVideoEnded(false);
    }
  };

  const toggleMute = () => {
    if (videoRef.current) {
      videoRef.current.muted = !isMuted;
      setIsMuted(!isMuted);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-hidden bg-[#0A0E14]/90 backdrop-blur-xl transition-all duration-500">
      {/* Ambient background glow behind the centered hero card */}
      <div className="absolute w-[600px] h-[600px] rounded-full bg-lagoon/20 blur-[130px] pointer-events-none animate-ambient-glow" />

      {/* Centered Hero Video Card */}
      <div
        className={`relative w-full max-w-3xl bg-[#111720]/95 border border-white/10 rounded-3xl shadow-[0_0_80px_rgba(31,111,120,0.3)] overflow-hidden flex flex-col transition-all duration-500 ${
          isExiting ? "animate-hero-out" : "animate-hero-in"
        }`}
      >
        {/* Top Header Bar */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10 bg-[#161E28]/80 backdrop-blur-md">
          <div className="flex items-center gap-3.5">
            <div className="relative w-10 h-10 rounded-xl overflow-hidden border border-lagoon/50 shadow-md p-0.5 bg-black/40">
              <Image
                src="/learnos_logo.png"
                alt="LearnOS Mascot Logo"
                fill
                className="object-cover"
                priority
              />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold text-white tracking-tight">LearnOS</h1>
                <span className="text-[10px] font-mono uppercase tracking-widest px-2 py-0.5 rounded-full bg-lagoon/25 text-lagoon-light border border-lagoon/40 font-semibold">
                  Local-First AI Desk
                </span>
              </div>
              <p className="text-xs text-slate-400">Grounded Evidence Engine · 100% On-Device Privacy</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={toggleMute}
              className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
              title={isMuted ? "Unmute audio" : "Mute audio"}
            >
              {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4 text-lagoon-light" />}
            </button>

            <button
              onClick={handleDismiss}
              className="group px-4 py-2 text-xs font-semibold rounded-xl bg-gradient-to-r from-lagoon to-[#2FA4B0] hover:from-lagoon-hover hover:to-lagoon text-white transition-all flex items-center gap-2 shadow-lg shadow-lagoon/30 cursor-pointer"
            >
              <span>Enter Workspace</span>
              <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
            </button>
          </div>
        </div>

        {/* Video Player Display */}
        <div className="relative aspect-video bg-black flex items-center justify-center overflow-hidden">
          <video
            ref={videoRef}
            src="/learnos_intro.mp4"
            autoPlay
            playsInline
            muted={isMuted}
            onTimeUpdate={handleTimeUpdate}
            onEnded={handleEnded}
            className="w-full h-full object-contain"
          />

          {/* Replay Overlay when video finishes */}
          {isVideoEnded && (
            <div className="absolute inset-0 bg-black/70 backdrop-blur-xs flex flex-col items-center justify-center gap-3 animate-in fade-in duration-300">
              <p className="text-sm font-semibold text-white">Intro Complete</p>
              <div className="flex items-center gap-3">
                <button
                  onClick={handleReplay}
                  className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white text-xs font-medium rounded-xl flex items-center gap-2 transition-colors cursor-pointer border border-white/10"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Replay Intro
                </button>
                <button
                  onClick={handleDismiss}
                  className="px-5 py-2 bg-lagoon hover:bg-lagoon-hover text-white text-xs font-semibold rounded-xl flex items-center gap-2 shadow-lg shadow-lagoon/40 transition-colors cursor-pointer"
                >
                  Enter Workspace <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* Subtle scrubber line at the bottom */}
          <div className="absolute bottom-0 left-0 right-0 h-1 bg-white/10">
            <div
              className="h-full bg-gradient-to-r from-lagoon to-amber-300 transition-all duration-100 ease-linear shadow-[0_0_8px_rgba(31,111,120,0.8)]"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>

        {/* Bottom Feature Badges Bar */}
        <div className="px-6 py-4 bg-[#141B24] border-t border-white/5 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1.5 text-slate-300">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              <span>Grounded Citations</span>
            </span>
            <span className="flex items-center gap-1.5 text-slate-300">
              <Cpu className="w-3.5 h-3.5 text-amber-400" />
              <span>RTX GPU Offload</span>
            </span>
            <span className="flex items-center gap-1.5 text-slate-300">
              <Sparkles className="w-3.5 h-3.5 text-lagoon-light" />
              <span>BGE-M3 + Qwen 2.5</span>
            </span>
          </div>

          <div className="text-[11px] font-mono text-slate-500">
            Press <kbd className="px-1.5 py-0.5 rounded bg-white/10 text-slate-300 border border-white/10">Esc</kbd> to skip
          </div>
        </div>
      </div>
    </div>
  );
}
