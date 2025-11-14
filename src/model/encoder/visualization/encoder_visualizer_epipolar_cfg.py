from dataclasses import dataclass

# This is in a separate file to avoid circular imports.


@dataclass
class EncoderVisualizerEpipolarCfg:
    num_samples: int
    min_resolution: int
    export_ply: bool
    export_ply_per_branch: bool = False  # Export separate PLY files for each branch
