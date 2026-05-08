"""
数据适配器模块
"""
from .base import Adapter
from .his_fee_adapter import HisFeeAdapter
from .emr_prescription_adapter import EmrPrescriptionAdapter
from .hospitalization_adapter import HospitalizationAdapter

__all__ = ["Adapter", "HisFeeAdapter", "EmrPrescriptionAdapter", "HospitalizationAdapter"]