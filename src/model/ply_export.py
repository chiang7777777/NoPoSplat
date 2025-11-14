from pathlib import Path

import numpy as np
import torch
from einops import einsum, rearrange
from jaxtyping import Float
from plyfile import PlyData, PlyElement
from scipy.spatial.transform import Rotation as R
from torch import Tensor


def construct_list_of_attributes(num_rest: int) -> list[str]:
    attributes = ["x", "y", "z", "nx", "ny", "nz"]
    for i in range(3):
        attributes.append(f"f_dc_{i}")
    for i in range(num_rest):
        attributes.append(f"f_rest_{i}")
    attributes.append("opacity")
    for i in range(3):
        attributes.append(f"scale_{i}")
    for i in range(4):
        attributes.append(f"rot_{i}")
    return attributes


def export_ply(
    means: Float[Tensor, "gaussian 3"],
    scales: Float[Tensor, "gaussian 3"],
    rotations: Float[Tensor, "gaussian 4"],
    harmonics: Float[Tensor, "gaussian 3 d_sh"],
    opacities: Float[Tensor, " gaussian"],
    path: Path,
    shift_and_scale: bool = False,
    save_sh_dc_only: bool = True,
):
    if shift_and_scale:
        # Shift the scene so that the median Gaussian is at the origin.
        means = means - means.median(dim=0).values

        # Rescale the scene so that most Gaussians are within range [-1, 1].
        scale_factor = means.abs().quantile(0.95, dim=0).max()
        means = means / scale_factor
        scales = scales / scale_factor

    # Apply the rotation to the Gaussian rotations.
    rotations = R.from_quat(rotations.detach().cpu().numpy()).as_matrix()
    rotations = R.from_matrix(rotations).as_quat()
    x, y, z, w = rearrange(rotations, "g xyzw -> xyzw g")
    rotations = np.stack((w, x, y, z), axis=-1)

    # Since current model use SH_degree = 4,
    # which require large memory to store, we can only save the DC band to save memory.
    f_dc = harmonics[..., 0]
    f_rest = harmonics[..., 1:].flatten(start_dim=1)

    dtype_full = [(attribute, "f4") for attribute in construct_list_of_attributes(0 if save_sh_dc_only else f_rest.shape[1])]
    elements = np.empty(means.shape[0], dtype=dtype_full)
    attributes = [
        means.detach().cpu().numpy(),
        torch.zeros_like(means).detach().cpu().numpy(),
        f_dc.detach().cpu().contiguous().numpy(),
        f_rest.detach().cpu().contiguous().numpy(),
        opacities[..., None].detach().cpu().numpy(),
        scales.log().detach().cpu().numpy(),
        rotations,
    ]
    if save_sh_dc_only:
        # remove f_rest from attributes
        attributes.pop(3)

    attributes = np.concatenate(attributes, axis=1)
    elements[:] = list(map(tuple, attributes))
    path.parent.mkdir(exist_ok=True, parents=True)
    PlyData([PlyElement.describe(elements, "vertex")]).write(path)


def export_ply_per_branch(
    means: Float[Tensor, "view ... 3"],
    scales: Float[Tensor, "view ... 3"],
    rotations: Float[Tensor, "view ... 4"],
    harmonics: Float[Tensor, "view ... 3 d_sh"],
    opacities: Float[Tensor, "view ..."],
    base_path: Path,
    shift_and_scale: bool = False,
    save_sh_dc_only: bool = True,
):
    """
    Export Gaussians from each branch/view to separate PLY files.

    Args:
        means: Gaussian means with shape (num_views, ..., 3)
        scales: Gaussian scales with shape (num_views, ..., 3)
        rotations: Gaussian rotations with shape (num_views, ..., 4)
        harmonics: Spherical harmonics with shape (num_views, ..., 3, d_sh)
        opacities: Gaussian opacities with shape (num_views, ...)
        base_path: Base path for output files (e.g., "output/gaussians/scene.ply")
                   Will be saved as "output/gaussians/scene_branch0.ply", etc.
        shift_and_scale: Whether to normalize the scene
        save_sh_dc_only: Whether to save only the DC component of SH
    """
    num_views = means.shape[0]

    # Create branch-specific paths
    base_dir = base_path.parent
    base_name = base_path.stem
    suffix = base_path.suffix

    for view_idx in range(num_views):
        # Flatten all dimensions except the last one (xyz, quaternion, etc.)
        view_means = rearrange(means[view_idx], "... xyz -> (...) xyz")
        view_scales = rearrange(scales[view_idx], "... xyz -> (...) xyz")
        view_rotations = rearrange(rotations[view_idx], "... xyzw -> (...) xyzw")
        view_harmonics = rearrange(harmonics[view_idx], "... c d_sh -> (...) c d_sh")
        view_opacities = rearrange(opacities[view_idx], "... -> (...)")

        # Generate path for this branch
        branch_path = base_dir / f"{base_name}_branch{view_idx}{suffix}"

        # Export using the original export_ply function
        export_ply(
            view_means,
            view_scales,
            view_rotations,
            view_harmonics,
            view_opacities,
            branch_path,
            shift_and_scale=shift_and_scale,
            save_sh_dc_only=save_sh_dc_only,
        )

        print(f"Exported branch {view_idx} to {branch_path}")
