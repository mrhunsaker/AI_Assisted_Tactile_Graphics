from types import SimpleNamespace

from app.torch_device import is_rocm_runtime, select_torch_device


def fake_torch(*, hip=None, cuda_available=False, mps_available=False):
    return SimpleNamespace(
        version=SimpleNamespace(hip=hip),
        cuda=SimpleNamespace(is_available=lambda: cuda_available),
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: mps_available)),
        device=lambda name: name,
    )


def test_selects_rocm_device_only_for_hip_runtime():
    torch = fake_torch(hip='6.3.0', cuda_available=True)
    assert select_torch_device(torch) == 'cuda'
    assert is_rocm_runtime(torch) is True


def test_does_not_select_nvidia_cuda_runtime():
    torch = fake_torch(cuda_available=True)
    assert select_torch_device(torch) == 'cpu'
    assert is_rocm_runtime(torch) is False


def test_selects_mps_when_rocm_is_unavailable():
    torch = fake_torch(mps_available=True)
    assert select_torch_device(torch) == 'mps'


def test_falls_back_to_cpu_when_no_accelerator_is_available():
    assert select_torch_device(fake_torch()) == 'cpu'
