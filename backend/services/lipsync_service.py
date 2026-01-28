"""
Lip Sync Service for AI Digital Human System
Generates lip animation data from audio for digital human rendering
"""

import asyncio
import time
import numpy as np
from typing import Optional, Dict, Any, List, AsyncGenerator
from dataclasses import dataclass
from loguru import logger

from config import settings
from models.message import LipSyncResult, LipSyncFrame


# Standard viseme mapping (based on Microsoft Speech viseme IDs)
VISEME_MAPPING = {
    "standard": {
        0: "sil",      # Silence
        1: "aa",       # æ, ə, ʌ
        2: "ah",       # ɑ
        3: "ao",       # ɔ
        4: "ey",       # e, eɪ
        5: "eh",       # ɛ
        6: "ih",       # ɪ
        7: "iy",       # i
        8: "oh",       # o, oʊ
        9: "ow",       # aʊ
        10: "uh",      # ʊ
        11: "uw",      # u
        12: "er",      # ɝ
        13: "ay",      # aɪ
        14: "oy",      # ɔɪ
        15: "k_g_ng",  # k, g, ŋ
        16: "t_d_n",   # t, d, n
        17: "l",       # l
        18: "r",       # r
        19: "s_z",     # s, z
        20: "sh_ch_j", # ʃ, ʧ, ʤ
        21: "th_dh",   # θ, ð
        22: "f_v",     # f, v
        23: "b_p_m",   # b, p, m
        24: "w_oo",    # w, u:
    },
    # Simplified Chinese specific
    "chinese": {
        "a": "aa",
        "o": "oh",
        "e": "eh",
        "i": "iy",
        "u": "uw",
        "v": "uw",  # ü
        "ai": "ay",
        "ei": "ey",
        "ao": "ao",
        "ou": "ow",
        "an": "aa",
        "en": "eh",
        "ang": "ao",
        "eng": "eh",
        "ong": "oh",
        "ia": "aa",
        "ie": "eh",
        "iu": "uw",
        "ian": "aa",
        "in": "iy",
        "iang": "ao",
        "ing": "iy",
        "iong": "oh",
        "ua": "aa",
        "uo": "oh",
        "uai": "ay",
        "ui": "uw",
        "uan": "aa",
        "un": "uw",
        "uang": "ao",
        "b": "b_p_m",
        "p": "b_p_m",
        "m": "b_p_m",
        "f": "f_v",
        "d": "t_d_n",
        "t": "t_d_n",
        "n": "t_d_n",
        "l": "l",
        "g": "k_g_ng",
        "k": "k_g_ng",
        "h": "k_g_ng",
        "j": "sh_ch_j",
        "q": "sh_ch_j",
        "x": "sh_ch_j",
        "zh": "sh_ch_j",
        "ch": "sh_ch_j",
        "sh": "sh_ch_j",
        "r": "r",
        "z": "s_z",
        "c": "s_z",
        "s": "s_z",
        "y": "iy",
        "w": "w_oo",
    }
}

# Blend shape weights for each viseme
BLEND_SHAPE_WEIGHTS = {
    "sil": {"mouth_open": 0.0, "mouth_wide": 0.0, "lips_round": 0.0},
    "aa": {"mouth_open": 0.8, "mouth_wide": 0.4, "lips_round": 0.0},
    "ah": {"mouth_open": 0.9, "mouth_wide": 0.3, "lips_round": 0.0},
    "ao": {"mouth_open": 0.7, "mouth_wide": 0.0, "lips_round": 0.4},
    "ey": {"mouth_open": 0.4, "mouth_wide": 0.5, "lips_round": 0.0},
    "eh": {"mouth_open": 0.5, "mouth_wide": 0.4, "lips_round": 0.0},
    "ih": {"mouth_open": 0.3, "mouth_wide": 0.3, "lips_round": 0.0},
    "iy": {"mouth_open": 0.2, "mouth_wide": 0.6, "lips_round": 0.0},
    "oh": {"mouth_open": 0.6, "mouth_wide": 0.0, "lips_round": 0.6},
    "ow": {"mouth_open": 0.5, "mouth_wide": 0.0, "lips_round": 0.5},
    "uh": {"mouth_open": 0.4, "mouth_wide": 0.0, "lips_round": 0.3},
    "uw": {"mouth_open": 0.3, "mouth_wide": 0.0, "lips_round": 0.8},
    "er": {"mouth_open": 0.4, "mouth_wide": 0.2, "lips_round": 0.2},
    "ay": {"mouth_open": 0.6, "mouth_wide": 0.4, "lips_round": 0.0},
    "oy": {"mouth_open": 0.5, "mouth_wide": 0.3, "lips_round": 0.4},
    "k_g_ng": {"mouth_open": 0.3, "mouth_wide": 0.2, "lips_round": 0.0},
    "t_d_n": {"mouth_open": 0.2, "mouth_wide": 0.1, "lips_round": 0.0},
    "l": {"mouth_open": 0.3, "mouth_wide": 0.2, "lips_round": 0.0},
    "r": {"mouth_open": 0.3, "mouth_wide": 0.3, "lips_round": 0.2},
    "s_z": {"mouth_open": 0.1, "mouth_wide": 0.4, "lips_round": 0.0},
    "sh_ch_j": {"mouth_open": 0.2, "mouth_wide": 0.3, "lips_round": 0.3},
    "th_dh": {"mouth_open": 0.2, "mouth_wide": 0.3, "lips_round": 0.0},
    "f_v": {"mouth_open": 0.1, "mouth_wide": 0.2, "lips_round": 0.0},
    "b_p_m": {"mouth_open": 0.0, "mouth_wide": 0.0, "lips_round": 0.0},
    "w_oo": {"mouth_open": 0.2, "mouth_wide": 0.0, "lips_round": 0.7},
}


@dataclass
class AudioFeatures:
    """Extracted audio features for lip sync"""
    energy: np.ndarray
    pitch: np.ndarray
    mfcc: np.ndarray
    timestamps: np.ndarray


class LipSyncService:
    """
    Lip Sync Service
    Generates lip animation data from audio
    """
    
    def __init__(self):
        self.fps = settings.lipsync.fps
        self.smoothing_factor = settings.lipsync.smoothing_factor
        self.viseme_mapping = VISEME_MAPPING.get(
            settings.lipsync.viseme_mapping,
            VISEME_MAPPING["standard"]
        )
        self._initialized = False
        
    async def initialize(self):
        """Initialize lip sync service"""
        if self._initialized:
            return
            
        try:
            # Import required libraries
            import librosa
            self._initialized = True
            logger.info("Lip sync service initialized")
            
        except Exception as e:
            logger.error(f"Lip sync initialization failed: {e}")
            self._initialized = True  # Allow fallback mode
    
    async def shutdown(self):
        """Shutdown lip sync service"""
        logger.info("Shutting down lip sync service")
        self._initialized = False
    
    async def generate_lipsync(
        self,
        audio_data: bytes,
        sample_rate: int = 16000,
        text: Optional[str] = None
    ) -> LipSyncResult:
        """Generate lip sync data from audio"""
        start_time = time.time()
        
        try:
            # Extract audio features
            features = await self._extract_features(audio_data, sample_rate)
            
            # Generate viseme sequence
            frames = await self._generate_frames(features, text)
            
            # Apply smoothing
            frames = self._smooth_frames(frames)
            
            duration = len(features.timestamps) / sample_rate if len(features.timestamps) > 0 else 0
            
            return LipSyncResult(
                frames=frames,
                duration=duration,
                fps=self.fps,
                processing_time=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"Lip sync generation error: {e}")
            return LipSyncResult(
                frames=[],
                duration=0,
                fps=self.fps,
                processing_time=time.time() - start_time
            )
    
    async def generate_lipsync_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        sample_rate: int = 16000
    ) -> AsyncGenerator[List[LipSyncFrame], None]:
        """Generate lip sync data from streaming audio"""
        buffer = b""
        chunk_duration = 1.0 / self.fps  # Duration per frame
        samples_per_chunk = int(sample_rate * chunk_duration * 2)  # 16-bit audio
        
        frame_index = 0
        
        async for audio_chunk in audio_stream:
            buffer += audio_chunk
            
            while len(buffer) >= samples_per_chunk:
                chunk_data = buffer[:samples_per_chunk]
                buffer = buffer[samples_per_chunk:]
                
                # Analyze chunk
                frame = await self._analyze_chunk(
                    chunk_data,
                    sample_rate,
                    frame_index / self.fps
                )
                
                yield [frame]
                frame_index += 1
    
    async def _extract_features(
        self,
        audio_data: bytes,
        sample_rate: int
    ) -> AudioFeatures:
        """Extract audio features for lip sync"""
        import librosa
        
        # Convert bytes to numpy array
        audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
        
        # Ensure mono
        if len(audio_array.shape) > 1:
            audio_array = audio_array.mean(axis=1)
        
        # Resample if needed
        if sample_rate != 16000:
            audio_array = librosa.resample(audio_array, orig_sr=sample_rate, target_sr=16000)
            sample_rate = 16000
        
        # Extract features
        hop_length = int(sample_rate / self.fps)
        
        # Energy/RMS
        rms = librosa.feature.rms(y=audio_array, hop_length=hop_length)[0]
        
        # Pitch (F0)
        f0, voiced_flag, voiced_probs = librosa.pyin(
            audio_array,
            fmin=librosa.note_to_hz('C2'),
            fmax=librosa.note_to_hz('C7'),
            hop_length=hop_length
        )
        
        # MFCC
        mfcc = librosa.feature.mfcc(
            y=audio_array,
            sr=sample_rate,
            n_mfcc=13,
            hop_length=hop_length
        )
        
        # Timestamps
        timestamps = np.arange(len(rms)) / self.fps
        
        return AudioFeatures(
            energy=rms,
            pitch=f0,
            mfcc=mfcc,
            timestamps=timestamps
        )
    
    async def _generate_frames(
        self,
        features: AudioFeatures,
        text: Optional[str] = None
    ) -> List[LipSyncFrame]:
        """Generate lip sync frames from features"""
        frames = []
        
        # Normalize energy
        energy = features.energy
        if energy.max() > 0:
            energy = energy / energy.max()
        
        for i, timestamp in enumerate(features.timestamps):
            # Determine viseme from energy and MFCC
            energy_val = energy[i] if i < len(energy) else 0
            
            if energy_val < 0.1:
                viseme = "sil"
            else:
                # Use MFCC to estimate viseme
                viseme = self._estimate_viseme_from_mfcc(
                    features.mfcc[:, i] if i < features.mfcc.shape[1] else None,
                    energy_val
                )
            
            # Get blend shape weights
            weights = BLEND_SHAPE_WEIGHTS.get(viseme, BLEND_SHAPE_WEIGHTS["sil"])
            
            # Scale by energy
            mouth_open = weights["mouth_open"] * energy_val
            mouth_wide = weights["mouth_wide"] * energy_val
            
            frame = LipSyncFrame(
                timestamp=timestamp,
                viseme=viseme,
                weight=energy_val,
                mouth_open=mouth_open,
                mouth_wide=mouth_wide
            )
            frames.append(frame)
        
        return frames
    
    async def _analyze_chunk(
        self,
        audio_chunk: bytes,
        sample_rate: int,
        timestamp: float
    ) -> LipSyncFrame:
        """Analyze single audio chunk for lip sync"""
        # Convert to numpy
        audio_array = np.frombuffer(audio_chunk, dtype=np.int16).astype(np.float32) / 32768.0
        
        # Calculate energy
        energy = np.sqrt(np.mean(audio_array ** 2))
        normalized_energy = min(energy * 5, 1.0)  # Scale and clamp
        
        if normalized_energy < 0.1:
            viseme = "sil"
        else:
            # Simple energy-based viseme selection
            if normalized_energy > 0.7:
                viseme = "aa"  # Open mouth
            elif normalized_energy > 0.4:
                viseme = "eh"  # Medium open
            else:
                viseme = "iy"  # Slight open
        
        weights = BLEND_SHAPE_WEIGHTS.get(viseme, BLEND_SHAPE_WEIGHTS["sil"])
        
        return LipSyncFrame(
            timestamp=timestamp,
            viseme=viseme,
            weight=normalized_energy,
            mouth_open=weights["mouth_open"] * normalized_energy,
            mouth_wide=weights["mouth_wide"] * normalized_energy
        )
    
    def _estimate_viseme_from_mfcc(
        self,
        mfcc: Optional[np.ndarray],
        energy: float
    ) -> str:
        """Estimate viseme from MFCC features"""
        if mfcc is None or len(mfcc) == 0:
            return "sil" if energy < 0.1 else "aa"
        
        # Use first few MFCCs to estimate vowel/consonant
        # This is a simplified approach
        mfcc_mean = np.mean(mfcc[:5])
        
        if energy < 0.1:
            return "sil"
        elif mfcc_mean > 50:
            return "aa"
        elif mfcc_mean > 30:
            return "eh"
        elif mfcc_mean > 10:
            return "iy"
        elif mfcc_mean > -10:
            return "oh"
        else:
            return "uw"
    
    def _smooth_frames(self, frames: List[LipSyncFrame]) -> List[LipSyncFrame]:
        """Apply smoothing to animation frames"""
        if len(frames) < 3:
            return frames
        
        smoothed = []
        alpha = self.smoothing_factor
        
        for i, frame in enumerate(frames):
            if i == 0 or i == len(frames) - 1:
                smoothed.append(frame)
            else:
                prev = frames[i - 1]
                next_frame = frames[i + 1]
                
                # Smooth mouth values
                smooth_open = (
                    alpha * prev.mouth_open +
                    (1 - 2 * alpha) * frame.mouth_open +
                    alpha * next_frame.mouth_open
                )
                smooth_wide = (
                    alpha * prev.mouth_wide +
                    (1 - 2 * alpha) * frame.mouth_wide +
                    alpha * next_frame.mouth_wide
                )
                
                smoothed.append(LipSyncFrame(
                    timestamp=frame.timestamp,
                    viseme=frame.viseme,
                    weight=frame.weight,
                    mouth_open=smooth_open,
                    mouth_wide=smooth_wide
                ))
        
        return smoothed
    
    def get_blend_shapes(self, viseme: str) -> Dict[str, float]:
        """Get blend shape weights for a viseme"""
        return BLEND_SHAPE_WEIGHTS.get(viseme, BLEND_SHAPE_WEIGHTS["sil"])


# Singleton instance
lipsync_service = LipSyncService()
