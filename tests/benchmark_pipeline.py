"""
性能基准测试模块
测试大数据量下分析pipeline的性能
"""
import time
import random
import json
import os
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.pipelines.analysis_pipeline import AnalysisPipeline
from src.adapters.his_fee_adapter import HisFeeAdapter
from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
from src.adapters.hospitalization_adapter import HospitalizationAdapter


def generate_large_dataset(output_path: str, num_records: int) -> None:
    """
    生成大量模拟数据用于性能测试

    Args:
        output_path: 输出文件路径
        num_records: 记录数量
    """
    depts = ["内科", "外科", "儿科", "妇产科", "急诊科", "ICU", "手术室", "药房", "检验科", "影像科"]
    time_periods = [f"2024-{str(m).zfill(2)}" for m in range(1, 13)]

    records = []
    for i in range(num_records):
        dept = random.choice(depts)
        period = random.choice(time_periods)
        records.append({
            "id": f"HIS_{i:08d}",
            "dept_name": dept,
            "time_period": period,
            "total_amount": random.uniform(10000, 500000),
            "drug_amount": random.uniform(3000, 200000),
            "visit_count": random.randint(50, 500),
            "inpatient_count": random.randint(10, 100)
        })

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False)


def benchmark_data_loading(data_sizes: list) -> dict:
    """
    测试不同数据量的加载性能

    Args:
        data_sizes: 数据量列表

    Returns:
        dict: 性能测试结果
    """
    results = {}

    for size in data_sizes:
        print(f"\n--- Testing with {size} records ---")

        # 生成测试数据
        test_data_path = Path(__file__).parent.parent / "data" / f"benchmark_his_{size}.json"
        generate_large_dataset(str(test_data_path), size)

        # 测试加载时间
        start_time = time.time()

        adapter = HisFeeAdapter({"data_path": str(test_data_path)})
        adapter.load()
        indicators = adapter.get_indicators()

        load_time = time.time() - start_time

        results[size] = {
            "load_time": load_time,
            "indicator_count": len(indicators) if indicators is not None else 0
        }

        print(f"  Loaded {len(indicators) if indicators else 0} indicators in {load_time:.3f}s")

        # 清理测试数据
        if test_data_path.exists():
            test_data_path.unlink()

    return results


def benchmark_full_pipeline(data_sizes: list) -> dict:
    """
    测试完整分析流程的性能

    Args:
        data_sizes: 数据量列表

    Returns:
        dict: 性能测试结果
    """
    results = {}

    for size in data_sizes:
        print(f"\n--- Full Pipeline Test with {size} records ---")

        # 生成测试数据
        test_data_dir = Path(__file__).parent.parent / "data" / "benchmark_sample"
        test_data_dir.mkdir(parents=True, exist_ok=True)

        his_path = test_data_dir / f"his_fee_benchmark_{size}.json"
        generate_large_dataset(str(his_path), size)

        # 创建简单的适配器配置
        adapter_configs = {
            "his_fee": {"data_path": str(his_path)},
            "prescription": {"data_path": str(test_data_dir / "prescription_data.json")},
            "hospitalization": {"data_path": str(test_data_dir / "hospitalization_data.json")}
        }

        # 测试完整流程时间
        start_time = time.time()

        pipeline = AnalysisPipeline(
            data_dir=str(test_data_dir),
            correlation_threshold=0.7,
            use_llm=False
        )

        try:
            pipeline.run()
            total_time = time.time() - start_time

            results[size] = {
                "total_time": total_time,
                "success": True
            }

            print(f"  Completed in {total_time:.3f}s")

        except Exception as e:
            results[size] = {
                "total_time": time.time() - start_time,
                "success": False,
                "error": str(e)
            }
            print(f"  Failed: {e}")

        # 清理
        if his_path.exists():
            his_path.unlink()

    return results


def run_benchmark_suite():
    """运行完整的性能基准测试套件"""
    print("=" * 60)
    print("质控指标侦探台账 - 性能基准测试")
    print("=" * 60)

    # 数据量测试点
    data_sizes = [100, 500, 1000]

    # 测试数据加载性能
    print("\n[1/2] 数据加载性能测试")
    load_results = benchmark_data_loading(data_sizes)

    # 测试完整流程性能
    print("\n[2/2] 完整流程性能测试")
    pipeline_results = benchmark_full_pipeline(data_sizes)

    # 输出汇总
    print("\n" + "=" * 60)
    print("性能基准测试结果汇总")
    print("=" * 60)

    print("\n数据加载性能:")
    for size, result in load_results.items():
        print(f"  {size} 条记录: {result['load_time']:.3f}s ({result['indicator_count']} 个指标)")

    print("\n完整流程性能:")
    for size, result in pipeline_results.items():
        if result['success']:
            print(f"  {size} 条记录: {result['total_time']:.3f}s")
        else:
            print(f"  {size} 条记录: FAILED - {result.get('error', 'unknown')}")

    return {
        "load_results": load_results,
        "pipeline_results": pipeline_results
    }


if __name__ == "__main__":
    results = run_benchmark_suite()

    # 输出到文件
    output_path = Path(__file__).parent.parent / "benchmark_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存到: {output_path}")