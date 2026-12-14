import React, { useEffect, useRef } from "react";
import * as echarts from "echarts";

export function EChartBox({
  option,
  height = 240,
}: {
  option: echarts.EChartsOption;
  height?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chart.setOption({
      backgroundColor: "transparent",
      textStyle: { color: "#94A3B8", fontFamily: "Inter, sans-serif" },
      ...option,
    });
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [option]);

  return <div ref={ref} style={{ height }} className="w-full" />;
}
