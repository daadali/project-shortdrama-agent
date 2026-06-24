"use client";

import { ProverbsCard } from "@/components/proverbs";
import { WeatherCard } from "@/components/weather";
import { AgentState } from "@/lib/types";
import {
  useCoAgent,
  useDefaultTool,
  useFrontendTool,
  useHumanInTheLoop,
  useRenderToolCall,
} from "@copilotkit/react-core";
import { useAgent } from "@copilotkit/react-core/v2";
import { ThreadContext } from "@/components/CopilotWrapper";
import { CopilotKitCSSProperties, CopilotSidebar, useChatContext } from "@copilotkit/react-ui";
import { useState, createContext, useContext, useRef, useEffect, useMemo } from "react";
import Script from "next/script";
import logo from './drama_iq_logo.png';
import ReactMarkdown from 'react-markdown';

// Create Context for Canvas State
const CanvasContext = createContext<{
  canvasWidgets: any[];
  setCanvasWidgets: React.Dispatch<React.SetStateAction<any[]>>;
}>({ canvasWidgets: [], setCanvasWidgets: () => {} });

function formatThreadDate(updatedAtStr: string) {
  try {
    // Force JavaScript to parse the database UTC timestamp as UTC by normalizing it to ISO zulu string
    const isoStr = updatedAtStr.includes("Z") || updatedAtStr.includes("+")
      ? updatedAtStr
      : updatedAtStr.replace(" ", "T") + "Z";
    
    const date = new Date(isoStr);
    const now = new Date();
    const isToday = date.toDateString() === now.toDateString();
    
    const timeStr = date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    if (isToday) {
      return `Today at ${timeStr}`;
    }
    
    const dateStr = date.toLocaleDateString([], { month: 'short', day: 'numeric' });
    return `${dateStr}, ${timeStr}`;
  } catch (e) {
    return "Recent Chat";
  }
}

// Reusable Preview Card Template
const PreviewCard = ({ 
  title, 
  subtitle, 
  children, 
  isAdded, 
  onAdd, 
  onCancel 
}: { 
  title: string; 
  subtitle?: string; 
  children: React.ReactNode; 
  isAdded: boolean; 
  onAdd: () => void; 
  onCancel?: () => void; 
}) => {
  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 my-2">
      <h3 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">{title}</h3>
      {subtitle && <p className="text-xs text-gray-500 dark:text-gray-400 mb-2">{subtitle}</p>}
      
      <div className="mb-3">
        {children}
      </div>

      <div className="flex justify-end space-x-2">
        {!isAdded && onCancel && (
          <button onClick={onCancel} className="px-3 py-1 text-xs font-medium text-gray-600 hover:text-gray-800">Cancel</button>
        )}
        <button 
          onClick={onAdd}
          disabled={isAdded}
          className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${isAdded ? 'bg-green-500 text-white cursor-default' : 'bg-blue-600 text-white hover:bg-blue-700'}`}
        >
          {isAdded ? '✓ Added' : 'Add'}
        </button>
      </div>
    </div>
  );
};

// Custom Component for Trend Tool Call in Sidebar
const TrendCard = ({ data }: { data: any }) => {
  const { canvasWidgets, setCanvasWidgets } = useContext(CanvasContext);
  const widgetId = `${data.country}-${data.metric}`;
  const isAdded = canvasWidgets.some(w => w.id === widgetId);
  
  const isIaa = data.is_iaa || data.metric === 'conversions' || data.metric === 'conversion_value';
  const valKey = isIaa ? 'conversions' : 'ipm';
  const growthKey = isIaa ? 'growth_conversions' : 'growth_ipm';
  const chartData = isIaa ? (data.theme_data?.by_conversions || data.theme_data?.by_ipm || []) : (data.theme_data?.by_ipm || []);
  const maxVal = chartData.length > 0 ? Math.max(...chartData.map((d: any) => (itemVal(d, valKey)))) : 1;

  function itemVal(d: any, key: string) {
    return typeof d[key] === 'number' ? d[key] : (typeof d.ipm === 'number' ? d.ipm : 0);
  }
  
  return (
    <PreviewCard
      title={isIaa ? "IAA Trend Analysis Generated" : "Trend Analysis Generated"}
      subtitle={`Country: ${data.country}`}
      isAdded={isAdded}
      onAdd={() => {
        setCanvasWidgets(prev => {
          if (prev.some(w => w.id === widgetId)) return prev;
          return [...prev, { id: widgetId, type: 'trend', data }];
        });
      }}
    >
      <h4 className="text-xs font-semibold mb-2 text-gray-800 dark:text-gray-200">
        {isIaa ? "Top Themes by Conversions" : "Top Themes by IPM"}
      </h4>
      <div className="space-y-2">
        {chartData.slice(0, 5).map((item: any, index: number) => {
          const val = typeof item[valKey] === 'number' ? item[valKey] : item.ipm || 0;
          const gr = typeof item[growthKey] === 'number' ? item[growthKey] : item.growth_ipm || 0;
          return (
            <div key={index} className="flex items-center">
              <div className="w-24 text-xs font-medium text-gray-700 dark:text-gray-300 truncate" title={item.label}>
                {item.label}
              </div>
              <div className="flex-1 mx-2 h-2 bg-gray-100 dark:bg-gray-700 rounded-full relative group">
                <div 
                  className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full" 
                  style={{ width: `${(val / maxVal) * 100}%` }}
                ></div>
                <div className="absolute hidden group-hover:block bg-gray-900 text-white text-xs py-0.5 px-1.5 rounded-md -top-6 left-1/2 transform -translate-x-1/2 whitespace-nowrap shadow-lg z-10">
                  {isIaa ? val : val.toFixed(2)}
                </div>
              </div>
              <div className="w-16 flex justify-end items-center">
                {!item.is_new ? (
                  <span className={`w-14 text-center text-xs py-0.5 rounded-full font-semibold ${gr > 0 ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
                    {gr > 0 ? '+' : ''}{gr.toFixed(0)}%
                  </span>
                ) : (
                  <span className="w-14 text-center text-xs py-0.5 rounded-full font-semibold bg-gray-100 text-gray-500">
                    New
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </PreviewCard>
  );
};

// Custom Component for Video Performance Table
const VideoPerformanceTable = ({ videos, title = "Top Performing Videos" }: { videos: any[], title?: string }) => {
  const [expandedImage, setExpandedImage] = useState<string | null>(null);
  
  if (!videos || videos.length === 0) return null;
  
  return (
    <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-4">
      <div className="flex justify-between items-center mb-3">
        <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-200">{title}</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
          <thead className="bg-gray-50 dark:bg-gray-900">
            <tr>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Thumbnail</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Video ID</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Theme</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Plot Elements</th>
              <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Setting</th>
            </tr>
          </thead>
          <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
            {videos.map((video: any, idx: number) => (
              <tr key={idx} className="hover:bg-gray-50 dark:hover:bg-gray-750">
                <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">
                  <img 
                    src={video.thumbnail_url} 
                    alt={`Thumbnail for ${video.external_video_id}`} 
                    className="w-24 h-auto rounded cursor-pointer hover:opacity-80 transition-opacity" 
                    onClick={() => setExpandedImage(video.thumbnail_url)}
                  />
                </td>
                <td className="px-4 py-2 whitespace-nowrap text-xs text-blue-600 dark:text-blue-400 font-medium">
                  <a href={`https://www.youtube.com/watch?v=${video.external_video_id}`} target="_blank" rel="noopener noreferrer" className="hover:underline">
                    {video.external_video_id}
                  </a>
                </td>
                <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300 truncate max-w-[150px]" title={video.theme_genre}>{video.theme_genre}</td>
                <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300 truncate max-w-[200px]" title={video.plot_elements}>{video.plot_elements}</td>
                <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300 truncate max-w-[150px]" title={video.setting}>{video.setting}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      
      {/* Modal for expanded image */}
      {expandedImage && (
        <div 
          className="fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50"
          onClick={() => setExpandedImage(null)}
        >
          <div className="relative max-w-4xl max-h-[90vh] overflow-hidden">
            <button 
              className="absolute top-4 right-4 text-white text-2xl font-bold hover:text-gray-300 focus:outline-none"
              onClick={() => setExpandedImage(null)}
            >
              ✕
            </button>
            <img 
              src={expandedImage} 
              alt="Expanded thumbnail" 
              className="max-w-full max-h-[90vh] object-contain rounded-lg"
            />
          </div>
        </div>
      )}
    </div>
  );
};

// Custom Component for Trend Canvas Widget
const TrendCanvasWidget = ({ data }: { data: any }) => {
  const retentionChartRef1 = useRef<HTMLDivElement>(null);
  const retentionChartRef2 = useRef<HTMLDivElement>(null);
  const isIaa = data.is_iaa || data.metric === 'conversions' || data.metric === 'conversion_value';
  const [metricType, setMetricType] = useState<'ipm' | 'installs' | 'conversions' | 'conversion_value'>(
    isIaa ? (data.metric === 'conversion_value' ? 'conversion_value' : 'conversions') : 'ipm'
  );
  const [activeTab, setActiveTab] = useState<'theme' | 'plot' | 'setting'>('theme');
  const [isClipped, setIsClipped] = useState(true);
  
  useEffect(() => {
    let myChart1: any = null;
    let myChart2: any = null;
    let resizeObserver: any = null;

    if ((window as any).echarts && data.retention_data) {
      const echarts = (window as any).echarts;
      const rData = data.retention_data;
      const dates = rData.event_dates || [];
      const installs = rData.installs || [];
      const inAppActions = rData.in_app_actions || [];
      const cpis = rData.cpi || [];
      const cpas = rData.cpa || [];

      const isDarkMode = document.documentElement.classList.contains('dark') || document.body.classList.contains('dark');
      const textColor = isDarkMode ? '#9CA3AF' : '#4B5563';
      const titleColor = isDarkMode ? '#F3F4F6' : '#1F2937';
      const borderColor = isDarkMode ? '#374151' : '#E5E7EB';

      // 1. Installs vs CPI Dual-Axis Chart
      if (retentionChartRef1.current) {
        myChart1 = echarts.init(retentionChartRef1.current, null, { renderer: 'svg' });
        const option1 = {
          title: {
            text: 'Installs & CPI',
            textStyle: { fontSize: 13, fontWeight: '600', color: titleColor }
          },
          tooltip: {
            trigger: 'axis',
            formatter: function (params: any) {
              let rel = params[0].name;
              params.forEach((p: any) => {
                let val = p.value;
                if (p.seriesName === 'CPI') {
                  val = '$' + (val !== undefined && val !== null ? Number(val).toFixed(2) : '0.00');
                } else {
                  val = val !== undefined && val !== null ? Number(val).toLocaleString() : '0';
                }
                rel += `<br/>${p.marker} ${p.seriesName}: <b>${val}</b>`;
              });
              return rel;
            }
          },
          legend: {
            data: ['Installs', 'CPI'],
            bottom: 0,
            textStyle: { color: textColor }
          },
          grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
          },
          xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLine: { lineStyle: { color: borderColor } },
            axisLabel: { color: textColor }
          },
          yAxis: [
            {
              type: 'value',
              name: 'Installs',
              position: 'left',
              axisLine: { show: true, lineStyle: { color: '#3b82f6' } },
              axisLabel: { color: textColor }
            },
            {
              type: 'value',
              name: 'CPI ($)',
              position: 'right',
              axisLine: { show: true, lineStyle: { color: '#ec4899' } },
              axisLabel: { 
                formatter: '${value}',
                color: textColor 
              }
            }
          ],
          series: [
            {
              name: 'Installs',
              type: 'line',
              data: installs,
              smooth: true,
              color: '#3b82f6',
              symbolSize: 6,
              lineStyle: { width: 3 }
            },
            {
              name: 'CPI',
              type: 'line',
              yAxisIndex: 1,
              data: cpis,
              smooth: true,
              color: '#ec4899',
              symbolSize: 6,
              lineStyle: { width: 3 }
            }
          ]
        };
        myChart1.setOption(option1);
      }

      // 2. In-App Actions vs CPA Dual-Axis Chart
      if (retentionChartRef2.current) {
        myChart2 = echarts.init(retentionChartRef2.current, null, { renderer: 'svg' });
        const option2 = {
          title: {
            text: 'In-App Actions & CPA',
            textStyle: { fontSize: 13, fontWeight: '600', color: titleColor }
          },
          tooltip: {
            trigger: 'axis',
            formatter: function (params: any) {
              let rel = params[0].name;
              params.forEach((p: any) => {
                let val = p.value;
                if (p.seriesName === 'CPA') {
                  val = '$' + (val !== undefined && val !== null ? Number(val).toFixed(2) : '0.00');
                } else {
                  val = val !== undefined && val !== null ? Number(val).toLocaleString() : '0';
                }
                rel += `<br/>${p.marker} ${p.seriesName}: <b>${val}</b>`;
              });
              return rel;
            }
          },
          legend: {
            data: ['In-App Actions', 'CPA'],
            bottom: 0,
            textStyle: { color: textColor }
          },
          grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
          },
          xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLine: { lineStyle: { color: borderColor } },
            axisLabel: { color: textColor }
          },
          yAxis: [
            {
              type: 'value',
              name: 'In-App Actions',
              position: 'left',
              axisLine: { show: true, lineStyle: { color: '#8b5cf6' } },
              axisLabel: { color: textColor }
            },
            {
              type: 'value',
              name: 'CPA ($)',
              position: 'right',
              axisLine: { show: true, lineStyle: { color: '#ec4899' } },
              axisLabel: { 
                formatter: '${value}',
                color: textColor 
              }
            }
          ],
          series: [
            {
              name: 'In-App Actions',
              type: 'line',
              data: inAppActions,
              smooth: true,
              color: '#8b5cf6',
              symbolSize: 6,
              lineStyle: { width: 3 }
            },
            {
              name: 'CPA',
              type: 'line',
              yAxisIndex: 1,
              data: cpas,
              smooth: true,
              color: '#ec4899',
              symbolSize: 6,
              lineStyle: { width: 3 }
            }
          ]
        };
        myChart2.setOption(option2);
      }

      resizeObserver = new ResizeObserver(() => {
        if (myChart1) myChart1.resize();
        if (myChart2) myChart2.resize();
      });
      if (retentionChartRef1.current) resizeObserver.observe(retentionChartRef1.current);
      if (retentionChartRef2.current) resizeObserver.observe(retentionChartRef2.current);
    }

    return () => {
      if (myChart1) myChart1.dispose();
      if (myChart2) myChart2.dispose();
      if (resizeObserver) resizeObserver.disconnect();
    };
  }, [data.retention_data]);
  
  const renderMarkdown = (text: string) => {
    if (!text) return "";
    const parts = text.split(/(\*\*.*?\*\*)/g);
    return parts.map((part, index) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={index} className="font-bold text-blue-800 dark:text-blue-400">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };
  
  const getChartData = (dimData: any) => {
    if (!dimData) return [];
    if (metricType === 'conversions') return dimData.by_conversions || dimData.by_ipm || [];
    if (metricType === 'conversion_value') return dimData.by_conversion_value || dimData.by_installs || [];
    return metricType === 'ipm' ? (dimData.by_ipm || []) : (dimData.by_installs || []);
  };
  
  const getValueKey = () => metricType;
  const getGrowthKey = () => (isIaa ? (metricType === 'conversion_value' ? 'growth_conversion_value' : 'growth_conversions') : 'growth_ipm') as any;
  
  const themeChart = getChartData(data.theme_data || {});
  const plotChart = getChartData(data.plot_data || {});
  const settingChart = getChartData(data.setting_data || {});
  
  const getTableData = () => {
    const dimData = activeTab === 'theme' ? data.theme_data : activeTab === 'plot' ? data.plot_data : data.setting_data;
    return getChartData(dimData);
  };
  
  const tableData = getTableData();
  const displayData = isClipped ? tableData.slice(0, 5) : tableData;
  
  const renderChartSection = (title: string, chartData: any[]) => {
    if (!chartData || chartData.length === 0) return null;
    const valueKey = getValueKey();
    const growthKey = getGrowthKey();
    const maxVal = Math.max(...chartData.map((d: any) => (typeof d[valueKey] === 'number' ? d[valueKey] : d.ipm || 0)));
    
    return (
      <div className="mb-6">
        <h3 className="text-sm font-semibold mb-3 text-gray-800 dark:text-gray-200">{title}</h3>
        <div className="space-y-3">
          {chartData.map((item: any, index: number) => {
            const val = typeof item[valueKey] === 'number' ? item[valueKey] : item.ipm || 0;
            const gr = typeof item[growthKey] === 'number' ? item[growthKey] : item.growth_ipm || 0;
            return (
              <div key={index} className="flex items-center">
                <div className="w-32 text-xs font-medium text-gray-700 dark:text-gray-300 truncate" title={item.label}>
                  {item.label}
                </div>
                <div className="flex-1 mx-4 h-3 bg-gray-100 dark:bg-gray-700 rounded-full relative group">
                  <div 
                    className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full transition-all duration-1000 relative" 
                    style={{ width: `${(val / (maxVal || 1)) * 100}%` }}
                  >
                    <div className="absolute hidden group-hover:block bg-white dark:bg-gray-800 text-gray-900 dark:text-white text-xs font-bold py-1 px-2 rounded border border-gray-200 dark:border-gray-700 shadow-md -top-8 right-0 transform translate-x-1/2 whitespace-nowrap z-20">
                      {val.toFixed(2)}
                      <div className="w-2 h-2 bg-white dark:bg-gray-800 border-r border-b border-gray-200 dark:border-gray-700 rotate-45 absolute bottom-[-4px] left-1/2 -translate-x-1/2"></div>
                    </div>
                  </div>
                </div>
                <div className="w-16 flex justify-end items-center">
                  {!item.is_new ? (
                    <span className={`w-14 text-center text-xs py-0.5 rounded-full font-semibold ${gr > 0 ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
                      {gr > 0 ? '+' : ''}{gr.toFixed(0)}%
                    </span>
                  ) : (
                    <span className="text-xs px-2 py-0.5 rounded-full font-semibold bg-gray-100 text-gray-500">
                      New
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };
  
  return (
    <div>
      <div className="flex flex-col mb-4">
        <div className="flex justify-between items-center">
          <h2 className="text-lg font-bold text-gray-900 dark:text-white">
            {isIaa ? `IAA Trend Analysis for ${data.country}` : `Trend Analysis for ${data.country}`}
          </h2>
          <div className="flex space-x-2">
            {isIaa ? (
              <>
                <button 
                  onClick={() => setMetricType('conversions')}
                  className={`px-3 py-1 text-xs font-medium rounded-md ${metricType === 'conversions' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                >
                  By Conversions
                </button>
                <button 
                  onClick={() => setMetricType('conversion_value')}
                  className={`px-3 py-1 text-xs font-medium rounded-md ${metricType === 'conversion_value' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                >
                  By Conversion Value
                </button>
              </>
            ) : (
              <>
                <button 
                  onClick={() => setMetricType('ipm')}
                  className={`px-3 py-1 text-xs font-medium rounded-md ${metricType === 'ipm' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                >
                  By IPM
                </button>
                <button 
                  onClick={() => setMetricType('installs')}
                  className={`px-3 py-1 text-xs font-medium rounded-md ${metricType === 'installs' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
                >
                  By Installs
                </button>
              </>
            )}
          </div>
        </div>
        {data.event_date && (
          <div className="text-xs text-gray-500 dark:text-gray-400 mt-1.5 flex items-center">
            <span className="mr-1">📅</span>
            <span>Query Date: </span>
            <span className="font-semibold text-blue-600 dark:text-blue-400 ml-1 mr-2">{data.event_date}</span>
            {data.prev_date && (
              <>
                <span>(compared to </span>
                <span className="font-semibold text-gray-700 dark:text-gray-300 ml-1">{data.prev_date}</span>
                <span>)</span>
              </>
            )}
          </div>
        )}
      </div>
      
      {/* Insights Section */}
      {(data.ui_insights?.length > 0 || data.detailed_analysis) && (
        <div className="mb-6 bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/30 dark:to-indigo-900/30 p-5 rounded-xl border border-blue-100 dark:border-blue-800 shadow-sm backdrop-blur-sm">
          <div className="flex items-center mb-3">
            <span className="text-lg mr-2">💡</span>
            <h3 className="text-sm font-bold text-blue-900 dark:text-blue-300">Strategic Insights</h3>
          </div>
          {data.ui_insights?.length > 0 ? (
            <ul className="space-y-2">
              {data.ui_insights.map((insight: string, idx: number) => (
                <li key={idx} className="text-xs text-gray-700 dark:text-gray-200 flex items-start">
                  <span className="text-blue-500 mr-2">•</span>
                  <span>{renderMarkdown(insight)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="text-xs text-gray-700 dark:text-gray-200 whitespace-pre-wrap">
              {renderMarkdown(data.detailed_analysis)}
            </div>
          )}
        </div>
      )}
      
      {/* Retention Chart Section */}
      {data.retention_data && (
        <div className="mb-8 border-b border-gray-200 dark:border-gray-700 pb-6">
          <div className="flex items-center mb-4">
            <span className="text-lg mr-2">📊</span>
            <h3 className="text-sm font-bold text-gray-900 dark:text-white">IAA Video Retention Reports</h3>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-gray-800/40 p-4 rounded-xl border border-gray-100 dark:border-gray-800 shadow-sm">
              <div ref={retentionChartRef1} style={{ width: '100%', height: '320px' }}></div>
            </div>
            <div className="bg-white dark:bg-gray-800/40 p-4 rounded-xl border border-gray-100 dark:border-gray-800 shadow-sm">
              <div ref={retentionChartRef2} style={{ width: '100%', height: '320px' }}></div>
            </div>
          </div>
        </div>
      )}
      
      {renderChartSection("Top Themes", themeChart)}
      {renderChartSection("Top Plot Elements", plotChart)}
      {renderChartSection("Top Settings", settingChart)}
      
      <VideoPerformanceTable videos={data.top_videos} />
      
      
      {/* Raw Data Section with Tabs */}
      <div className="mt-8 border-t border-gray-200 dark:border-gray-700 pt-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-200">Raw Data</h3>
          <div className="flex space-x-2">
            <button 
              onClick={() => setActiveTab('theme')}
              className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'theme' ? 'bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-white' : 'text-gray-500 hover:text-gray-700'}`}
            >
              Themes
            </button>
            <button 
              onClick={() => setActiveTab('plot')}
              className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'plot' ? 'bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-white' : 'text-gray-500 hover:text-gray-700'}`}
            >
              Plot Elements
            </button>
            <button 
              onClick={() => setActiveTab('setting')}
              className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'setting' ? 'bg-gray-200 dark:bg-gray-700 text-gray-800 dark:text-white' : 'text-gray-500 hover:text-gray-700'}`}
            >
              Settings
            </button>
          </div>
        </div>
        
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
            <thead className="bg-gray-50 dark:bg-gray-900">
              <tr>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Label</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">{isIaa ? "Metric Value" : "IPM"}</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">{isIaa ? "Conversions" : "Installs"}</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Growth</th>
              </tr>
            </thead>
            <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
              {displayData.map((item: any, idx: number) => {
                const val = typeof item[metricType] === 'number' ? item[metricType] : item.ipm || 0;
                const secVal = isIaa ? (item.conversions || 0) : item.installs;
                const gr = typeof item[getGrowthKey()] === 'number' ? item[getGrowthKey()] : item.growth_ipm || 0;
                return (
                  <tr key={idx} className="hover:bg-gray-50 dark:hover:bg-gray-750">
                    <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300 truncate max-w-[200px]" title={item.label}>{item.label}</td>
                    <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{val.toFixed(2)}</td>
                    <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{secVal}</td>
                    <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">
                      {!item.is_new ? (
                        <span className={gr > 0 ? 'text-green-600' : 'text-red-600'}>
                          {gr > 0 ? '+' : ''}{gr.toFixed(0)}%
                        </span>
                      ) : (
                        <span className="text-gray-400">New</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        
        {tableData.length > 5 && (
          <div className="mt-2 flex justify-center">
            <button 
              onClick={() => setIsClipped(!isClipped)}
              className="text-xs text-blue-600 hover:text-blue-800 font-medium"
            >
              {isClipped ? `Show More (${tableData.length - 5} more)` : 'Show Less'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};





// Custom Component for App Performance Tool Call in Sidebar
const AppPerformanceCard = ({ data }: { data: any }) => {
  const { canvasWidgets, setCanvasWidgets } = useContext(CanvasContext);
  const widgetId = `app-perf-${data.app_id}`;
  const isAdded = canvasWidgets.some(w => w.id === widgetId);
  
  const roasTrend = data.time_series_data?.target_app?.roas || [];
  const latestRoas = roasTrend.length > 0 ? roasTrend[roasTrend.length - 1] : 0;
  const firstRoas = roasTrend.length > 0 ? roasTrend[0] : 0;
  const growth = firstRoas > 0 ? ((latestRoas - firstRoas) / firstRoas) * 100 : 0;
  
  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 my-2">
      <h3 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">App Performance Analysis</h3>
      <div className="text-xs text-gray-600 dark:text-gray-400 mb-2">
        <div>App: {data.target_app_name || data.app_id}</div>
        <div className="flex justify-between items-center mt-1">
          <span>Latest ROAS: <span className="font-semibold">{latestRoas.toFixed(2)}</span></span>
          <span className={`px-1.5 py-0.5 rounded-full text-xs font-semibold ${growth > 0 ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
            {growth > 0 ? '+' : ''}{growth.toFixed(0)}%
          </span>
        </div>
      </div>
      <div className="flex justify-end space-x-2">
        {!isAdded && (
          <button className="px-3 py-1 text-xs font-medium text-gray-600 hover:text-gray-800">Cancel</button>
        )}
        <button 
          onClick={() => {
            setCanvasWidgets(prev => {
              if (prev.some(w => w.id === widgetId)) return prev;
              return [...prev, { id: widgetId, type: 'app_performance', data }];
            });
          }}
          disabled={isAdded}
          className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${isAdded ? 'bg-green-500 text-white cursor-default' : 'bg-blue-600 text-white hover:bg-blue-700'}`}
        >
          {isAdded ? '✓ Added' : 'Add'}
        </button>
      </div>
    </div>
  );
};

// Custom Component for Duration Tool Call in Sidebar
const DurationCard = ({ data }: { data: any }) => {
  const { canvasWidgets, setCanvasWidgets } = useContext(CanvasContext);
  const widgetId = `duration-${data.artifact_id || Math.random().toString(36).substring(2, 10)}`;
  const isAdded = canvasWidgets.some(w => w.id === widgetId);
  
  const renderMarkdown = (text: string) => {
    if (!text) return "";
    const parts = text.split(/(\*\*.*?\*\*)/g);
    return parts.map((part, index) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={index} className="font-bold text-blue-800 dark:text-blue-400">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };
  
  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 my-2">
      <h3 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">Duration Analysis</h3>
      <div className="text-xs text-gray-600 dark:text-gray-400 mb-2">
        <div>Pillars: {data.pillars ? (Array.isArray(data.pillars) ? data.pillars.join(', ') : data.pillars) : 'duration'}</div>
        <div className="mt-1">
          {data.ui_insights?.length > 0 ? (
            <p className="text-gray-600 dark:text-gray-400">{renderMarkdown(data.ui_insights[0])}</p>
          ) : (
            <p className="text-gray-500">Data ready for visualization.</p>
          )}
        </div>
      </div>
      
      {/* Preview Chart (Top 3 by IPM) */}
      <div className="mb-3 mt-2">
        <h4 className="text-xs font-semibold mb-1 text-gray-800 dark:text-gray-200">Top Durations by IPM</h4>
        <div className="space-y-1">
          {[...data.data]
            .sort((a, b) => b.avg_ipm - a.avg_ipm)
            .slice(0, 3)
            .map((item: any, index: number) => {
              const maxVal = Math.max(...data.data.map((d: any) => d.avg_ipm)) || 1;
              return (
                <div key={index} className="flex items-center">
                  <div className="w-16 text-xs font-medium text-gray-700 dark:text-gray-300 truncate" title={item.duration_bucket}>
                    {item.duration_bucket}
                  </div>
                  <div className="flex-1 mx-2 h-1.5 bg-gray-100 dark:bg-gray-700 rounded-full relative group">
                    <div 
                      className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 rounded-full" 
                      style={{ width: `${(item.avg_ipm / maxVal) * 100}%` }}
                    ></div>
                  </div>
                  <div className="w-8 flex justify-end items-center text-xs text-gray-600 dark:text-gray-400">
                    {item.avg_ipm.toFixed(1)}
                  </div>
                </div>
              );
            })}
        </div>
      </div>

      <div className="flex justify-end space-x-2">
        {!isAdded && (
          <button className="px-3 py-1 text-xs font-medium text-gray-600 hover:text-gray-800">Cancel</button>
        )}
        <button 
          onClick={() => {
            setCanvasWidgets(prev => {
              if (prev.some(w => w.id === widgetId)) return prev;
              return [...prev, { id: widgetId, type: 'duration', data }];
            });
          }}
          disabled={isAdded}
          className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${isAdded ? 'bg-green-500 text-white cursor-default' : 'bg-blue-600 text-white hover:bg-blue-700'}`}
        >
          {isAdded ? '✓ Added' : 'Add'}
        </button>
      </div>
    </div>
  );
};

// Custom Component for Trend Deep Dive Card in Sidebar
const TrendDeepDiveCard = ({ data }: { data: any }) => {
  const { canvasWidgets, setCanvasWidgets } = useContext(CanvasContext);
  const widgetId = `deep-dive-${data.themes.join('-')}`;
  const isAdded = canvasWidgets.some(w => w.id === widgetId);
  
  // Generate sparkline data
  const tsData = data.time_series_data || [];
  const dates = Array.from(new Set(tsData.map((d: any) => d.event_date))).sort();
  const points = dates.map((date: any) => {
    const dayData = tsData.filter((d: any) => d.event_date === date);
    const sumInstalls = dayData.reduce((acc: number, cur: any) => acc + cur.installs, 0);
    return sumInstalls;
  });
  
  const maxVal = points.length > 0 ? Math.max(...points) : 1;
  const minVal = points.length > 0 ? Math.min(...points) : 0;
  
  // Generate SVG path
  const width = 200;
  const height = 40;
  let d = '';
  if (points.length > 1) {
    const dx = width / (points.length - 1);
    d = `M 0,${height - ((points[0] - minVal) / (maxVal - minVal || 1)) * height}`;
    for (let i = 1; i < points.length; i++) {
      const x = i * dx;
      const y = height - ((points[i] - minVal) / (maxVal - minVal || 1)) * height;
      d += ` L ${x},${y}`;
    }
  }

  return (
    <PreviewCard
      title="Trend Deep Dive Generated"
      subtitle={`Themes: ${data.themes.join(', ')}`}
      isAdded={isAdded}
      onAdd={() => {
        setCanvasWidgets(prev => {
          if (prev.some(w => w.id === widgetId)) return prev;
          return [...prev, { id: widgetId, type: 'trend_deep_dive', data }];
        });
      }}
    >
      <div className="mt-2">
        <h4 className="text-xs font-semibold mb-1 text-gray-800 dark:text-gray-200">Installs Trend (Last 4 Weeks)</h4>
        {points.length > 1 ? (
          <div className="w-full h-10 bg-gray-50 dark:bg-gray-900/50 rounded-md flex items-center justify-center">
            <svg width="100%" height="100%" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
              <path d={d} fill="none" stroke="#3b82f6" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
        ) : (
          <div className="text-xs text-gray-500 dark:text-gray-400 text-center py-2">Not enough data for trend line</div>
        )}
      </div>
    </PreviewCard>
  );
};

// Custom Component for Trend Deep Dive Canvas Widget
const TrendDeepDiveCanvasWidget = ({ data, isPrintMode = false }: { data: any, isPrintMode?: boolean }) => {
  const chartRef = useRef<HTMLDivElement>(null);
  const [metricType, setMetricType] = useState<'ipm' | 'installs'>('ipm');
  const [isDetailedExpanded, setIsDetailedExpanded] = useState(false);
  
  useEffect(() => {
    if (chartRef.current && (window as any).echarts && data.time_series_data) {
      const echarts = (window as any).echarts;
      const myChart = echarts.init(chartRef.current, null, { renderer: 'svg' });
      
      const tsData = data.time_series_data;
      
      // Extract unique dates and themes
      const dates = Array.from(new Set(tsData.map((d: any) => d.event_date))).sort();
      const themes = Array.from(new Set(tsData.map((d: any) => d.theme_genre)));
      
      const valueKey = metricType === 'ipm' ? 'ipm' : 'installs';
      
      const series = themes.map((theme: string) => {
        const themeData = dates.map(date => {
          const point = tsData.find((d: any) => d.event_date === date && d.theme_genre === theme);
          return point ? point[valueKey] : 0;
        });
        
        return {
          name: theme,
          type: 'line',
          data: themeData,
          smooth: true,
          symbolSize: 6,
          lineStyle: { width: 3 }
        };
      });
      
      const isDarkMode = !isPrintMode && (document.documentElement.classList.contains('dark') || document.body.classList.contains('dark'));
      
      const textColor = isDarkMode ? '#9CA3AF' : '#4B5563';
      const titleColor = isDarkMode ? '#F3F4F6' : '#1F2937';
      const borderColor = isDarkMode ? '#374151' : '#E5E7EB';
      const tooltipBg = isDarkMode ? 'rgba(17, 24, 39, 0.95)' : 'rgba(255, 255, 255, 0.95)';
      const splitLineColor = isDarkMode ? '#374151' : '#F3F4F6';

      const option = {
        title: {
          text: `Trend Performance Over Time (${metricType.toUpperCase()})`,
          textStyle: { fontSize: 14, fontWeight: '600', color: titleColor }
        },
        tooltip: {
          trigger: 'axis',
          backgroundColor: tooltipBg,
          borderWidth: 1,
          borderColor: borderColor,
          padding: [10, 14],
          extraCssText: 'box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06); border-radius: 8px;',
          textStyle: {
            color: titleColor,
            fontSize: 12
          },
          formatter: function (params: any) {
            if (!params || params.length === 0) return '';
            let tooltipHtml = `<div style="font-weight: 600; margin-bottom: 6px; color: ${titleColor};">${params[0].name}</div>`;
            params.forEach((item: any) => {
              let val = item.value;
              if (typeof val === 'number') {
                val = val.toFixed(metricType === 'ipm' ? 2 : 0);
              }
              tooltipHtml += `
                <div style="display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 4px;">
                  <div style="display: flex; align-items: center; gap: 6px; color: ${textColor};">
                    ${item.marker}
                    <span>${item.seriesName}</span>
                  </div>
                  <div style="font-weight: 600; color: ${titleColor};">${val}</div>
                </div>
              `;
            });
            return tooltipHtml;
          }
        },
        legend: {
          data: themes,
          bottom: 0,
          textStyle: {
            color: textColor
          }
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '15%',
          containLabel: true
        },
        xAxis: {
          type: 'category',
          boundaryGap: false,
          data: dates,
          axisLine: { lineStyle: { color: borderColor } },
          axisLabel: { color: textColor }
        },
        yAxis: {
          type: 'value',
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { lineStyle: { color: splitLineColor } },
          axisLabel: { color: textColor }
        },
        series: series,
        color: ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899']
      };
      
      myChart.setOption(option);
      
      const resizeObserver = new ResizeObserver(() => {
        myChart.resize();
      });
      if (chartRef.current) {
        resizeObserver.observe(chartRef.current);
      }
      
      return () => {
        myChart.dispose();
        resizeObserver.disconnect();
      };
    }
  }, [data.time_series_data, metricType]);
  
  // Group videos by theme
  const videosByTheme: { [key: string]: any[] } = {};
  if (data.top_videos) {
    data.top_videos.forEach((video: any) => {
      if (!videosByTheme[video.theme_genre]) {
        videosByTheme[video.theme_genre] = [];
      }
      videosByTheme[video.theme_genre].push(video);
    });
  }
  
  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <div>
          <h2 className="text-lg font-bold text-gray-900 dark:text-white">Top Trend Deep Dive</h2>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Themes: {data.themes.join(', ')} | Countries: {data.countries.join(', ')}
          </p>
        </div>
        <div className="flex space-x-2">
          <button 
            onClick={() => setMetricType('ipm')}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${metricType === 'ipm' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 hover:bg-gray-200'}`}
          >
            IPM
          </button>
          <button 
            onClick={() => setMetricType('installs')}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${metricType === 'installs' ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 hover:bg-gray-200'}`}
          >
            Installs
          </button>
        </div>
      </div>
      
      {/* Strategic Insights (Moved to Top) */}
      {data.ui_insights && data.ui_insights.length > 0 && (
        <div className="bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/20 dark:to-indigo-900/20 p-5 rounded-xl border border-blue-100 dark:border-blue-800/30 mb-6">
          <h3 className="text-sm font-semibold text-blue-900 dark:text-blue-300 mb-3 flex items-center">
            <span className="mr-2">💡</span> Strategic Insights
          </h3>
          <ul className="space-y-2">
            {data.ui_insights.map((insight: string, idx: number) => (
              <li key={idx} className="text-xs text-blue-800 dark:text-blue-200 flex items-start">
                <span className="text-blue-500 mr-2">•</span>
                <span>
                  <ReactMarkdown
                    components={{
                      strong: ({node, ...props}) => <strong className="font-bold text-blue-800 dark:text-blue-400" {...props} />,
                      p: ({node, ...props}) => <span {...props} />
                    }}
                  >
                    {insight}
                  </ReactMarkdown>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Time Series Chart */}
      <div className="bg-white dark:bg-gray-800 p-4 rounded-xl border border-gray-200 dark:border-gray-700 mb-6">
        <div ref={chartRef} style={{ width: '100%', height: '400px' }}></div>
      </div>
      
      {/* Video Tables per Theme */}
      {Object.keys(videosByTheme).map((theme: string) => (
        <div key={theme} className="mb-6">
          <VideoPerformanceTable videos={videosByTheme[theme]} title={`Top Videos for Theme: ${theme}`} />
        </div>
      ))}
      
      {/* Detailed Analysis (Collapsible and Styled) */}
      {data.detailed_analysis && (
        <div className="bg-gradient-to-br from-gray-50 to-slate-50 dark:from-gray-900/20 dark:to-slate-900/20 p-5 rounded-xl border border-gray-200 dark:border-gray-700/30 mb-6">
          <button 
            onClick={() => setIsDetailedExpanded(!isDetailedExpanded)}
            className="w-full flex justify-between items-center text-sm font-semibold text-gray-800 dark:text-gray-200"
          >
            <span className="flex items-center">
              <span className="mr-2">📊</span> Detailed Analysis
            </span>
            <span>{isDetailedExpanded ? '▲' : '▼'}</span>
          </button>
          
          {isDetailedExpanded && (
            <div className="mt-3 text-xs text-gray-700 dark:text-gray-300 border-t border-gray-200 dark:border-gray-700 pt-3">
              <ReactMarkdown
                components={{
                  h2: ({node, ...props}) => <h3 className="text-sm font-bold text-gray-900 dark:text-white mt-4 mb-2" {...props} />,
                  h3: ({node, ...props}) => <h4 className="text-xs font-bold text-gray-900 dark:text-white mt-3 mb-1" {...props} />,
                  ul: ({node, ...props}) => <ul className="space-y-1 ml-2" {...props} />,
                  li: ({node, ...props}) => <li className="text-xs text-gray-700 dark:text-gray-300 flex items-start"><span className="text-blue-500 mr-2">•</span><span>{props.children}</span></li>,
                  p: ({node, ...props}) => <p className="text-xs text-gray-700 dark:text-gray-300 mb-1" {...props} />,
                  strong: ({node, ...props}) => <strong className="font-bold text-blue-800 dark:text-blue-400" {...props} />
                }}
              >
                {data.detailed_analysis}
              </ReactMarkdown>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// Custom Component for App Performance Canvas Widget
const AppPerformanceCanvasWidget = ({ data }: { data: any }) => {
  const chartRef = useRef<HTMLDivElement>(null);
  const retentionChartRef1 = useRef<HTMLDivElement>(null);
  const retentionChartRef2 = useRef<HTMLDivElement>(null);
  const [activeTab, setActiveTab] = useState<'roas' | 'installs' | 'cost'>('roas');
  const [isClipped, setIsClipped] = useState(true);
  
  const renderMarkdown = (text: string) => {
    if (!text) return "";
    const parts = text.split(/(\*\*.*?\*\*)/g);
    return parts.map((part, index) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={index} className="font-bold text-blue-800 dark:text-blue-400">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };
  
  const tsData = data.time_series_data;
  const weeks = tsData?.weeks || [];
  
  useEffect(() => {
    if (chartRef.current && (window as any).echarts && tsData) {
      const echarts = (window as any).echarts;
      const myChart = echarts.init(chartRef.current, null, { renderer: 'svg' });
      
      const targetData = tsData.target_app?.[activeTab] || [];
      const avgData = tsData.market_average?.[activeTab] || [];
      const bestData = tsData.market_best?.[activeTab] || [];
      
      const targetName = data.target_app_name || "Target App";
      const bestName = data.best_app_name || "Market Best";
      
      const series = [
        {
          name: targetName,
          type: 'line',
          data: targetData,
          smooth: true,
          color: '#3b82f6',
          yAxisIndex: 0
        },
        {
          name: 'Market Average',
          type: 'line',
          data: avgData,
          smooth: true,
          color: '#9ca3af',
          yAxisIndex: 0
        }
      ];
      
      if (bestData.length > 0) {
        series.push({
          name: bestName,
          type: 'line',
          data: bestData,
          smooth: true,
          color: '#10b981',
          yAxisIndex: 1
        });
      }
      
      const option = {
        tooltip: {
          trigger: 'axis',
          formatter: function (params: any) {
            let relVal = params[0].name + '<br/>';
            params.forEach((item: any) => {
              let val = item.value;
              if (typeof val === 'number') {
                val = val.toFixed(activeTab === 'installs' ? 0 : 2);
              }
              relVal += item.marker + item.seriesName + ': ' + val + '<br/>';
            });
            return relVal;
          }
        },
        legend: {
          data: series.map(s => s.name),
          bottom: 0
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '15%',
          containLabel: true
        },
        xAxis: {
          type: 'category',
          boundaryGap: false,
          data: weeks.map((w: string) => w.slice(5))
        },
        yAxis: [
          { 
            type: 'value', 
            name: activeTab.toUpperCase(),
            axisLabel: {
              formatter: function (value: number) {
                return activeTab === 'installs' ? value.toLocaleString() : value.toFixed(2);
              }
            }
          },
          { 
            type: 'value', 
            name: 'Best App ' + activeTab.toUpperCase(),
            axisLabel: {
              formatter: function (value: number) {
                return activeTab === 'installs' ? value.toLocaleString() : value.toFixed(2);
              }
            }
          }
        ],
        series: series
      };
      
      myChart.setOption(option);
      
      const resizeObserver = new ResizeObserver(() => {
        myChart.resize();
      });
      if (chartRef.current) {
        resizeObserver.observe(chartRef.current);
      }
      
      return () => {
        myChart.dispose();
        resizeObserver.disconnect();
      };
    }
  }, [data, activeTab, tsData]);

  useEffect(() => {
    let myChart1: any = null;
    let myChart2: any = null;
    let resizeObserver: any = null;

    if ((window as any).echarts && data.retention_data) {
      const echarts = (window as any).echarts;
      const rData = data.retention_data;
      const dates = rData.event_dates || [];
      const installs = rData.installs || [];
      const inAppActions = rData.in_app_actions || [];
      const cpis = rData.cpi || [];
      const cpas = rData.cpa || [];

      const isDarkMode = document.documentElement.classList.contains('dark') || document.body.classList.contains('dark');
      const textColor = isDarkMode ? '#9CA3AF' : '#4B5563';
      const titleColor = isDarkMode ? '#F3F4F6' : '#1F2937';
      const borderColor = isDarkMode ? '#374151' : '#E5E7EB';

      // 1. Installs vs CPI Dual-Axis Chart
      if (retentionChartRef1.current) {
        myChart1 = echarts.init(retentionChartRef1.current, null, { renderer: 'svg' });
        const option1 = {
          title: {
            text: 'Installs & CPI',
            textStyle: { fontSize: 13, fontWeight: '600', color: titleColor }
          },
          tooltip: {
            trigger: 'axis',
            formatter: function (params: any) {
              let rel = params[0].name;
              params.forEach((p: any) => {
                let val = p.value;
                if (p.seriesName === 'CPI') {
                  val = '$' + (val !== undefined && val !== null ? Number(val).toFixed(2) : '0.00');
                } else {
                  val = val !== undefined && val !== null ? Number(val).toLocaleString() : '0';
                }
                rel += `<br/>${p.marker} ${p.seriesName}: <b>${val}</b>`;
              });
              return rel;
            }
          },
          legend: {
            data: ['Installs', 'CPI'],
            bottom: 0,
            textStyle: { color: textColor }
          },
          grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
          },
          xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLine: { lineStyle: { color: borderColor } },
            axisLabel: { color: textColor }
          },
          yAxis: [
            {
              type: 'value',
              name: 'Installs',
              position: 'left',
              axisLine: { show: true, lineStyle: { color: '#3b82f6' } },
              axisLabel: { color: textColor }
            },
            {
              type: 'value',
              name: 'CPI ($)',
              position: 'right',
              axisLine: { show: true, lineStyle: { color: '#ec4899' } },
              axisLabel: { 
                formatter: '${value}',
                color: textColor 
              }
            }
          ],
          series: [
            {
              name: 'Installs',
              type: 'line',
              data: installs,
              smooth: true,
              color: '#3b82f6',
              symbolSize: 6,
              lineStyle: { width: 3 }
            },
            {
              name: 'CPI',
              type: 'line',
              yAxisIndex: 1,
              data: cpis,
              smooth: true,
              color: '#ec4899',
              symbolSize: 6,
              lineStyle: { width: 3 }
            }
          ]
        };
        myChart1.setOption(option1);
      }

      // 2. In-App Actions vs CPA Dual-Axis Chart
      if (retentionChartRef2.current) {
        myChart2 = echarts.init(retentionChartRef2.current, null, { renderer: 'svg' });
        const option2 = {
          title: {
            text: 'In-App Actions & CPA',
            textStyle: { fontSize: 13, fontWeight: '600', color: titleColor }
          },
          tooltip: {
            trigger: 'axis',
            formatter: function (params: any) {
              let rel = params[0].name;
              params.forEach((p: any) => {
                let val = p.value;
                if (p.seriesName === 'CPA') {
                  val = '$' + (val !== undefined && val !== null ? Number(val).toFixed(2) : '0.00');
                } else {
                  val = val !== undefined && val !== null ? Number(val).toLocaleString() : '0';
                }
                rel += `<br/>${p.marker} ${p.seriesName}: <b>${val}</b>`;
              });
              return rel;
            }
          },
          legend: {
            data: ['In-App Actions', 'CPA'],
            bottom: 0,
            textStyle: { color: textColor }
          },
          grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            containLabel: true
          },
          xAxis: {
            type: 'category',
            boundaryGap: false,
            data: dates,
            axisLine: { lineStyle: { color: borderColor } },
            axisLabel: { color: textColor }
          },
          yAxis: [
            {
              type: 'value',
              name: 'In-App Actions',
              position: 'left',
              axisLine: { show: true, lineStyle: { color: '#8b5cf6' } },
              axisLabel: { color: textColor }
            },
            {
              type: 'value',
              name: 'CPA ($)',
              position: 'right',
              axisLine: { show: true, lineStyle: { color: '#ec4899' } },
              axisLabel: { 
                formatter: '${value}',
                color: textColor 
              }
            }
          ],
          series: [
            {
              name: 'In-App Actions',
              type: 'line',
              data: inAppActions,
              smooth: true,
              color: '#8b5cf6',
              symbolSize: 6,
              lineStyle: { width: 3 }
            },
            {
              name: 'CPA',
              type: 'line',
              yAxisIndex: 1,
              data: cpas,
              smooth: true,
              color: '#ec4899',
              symbolSize: 6,
              lineStyle: { width: 3 }
            }
          ]
        };
        myChart2.setOption(option2);
      }

      resizeObserver = new ResizeObserver(() => {
        if (myChart1) myChart1.resize();
        if (myChart2) myChart2.resize();
      });
      if (retentionChartRef1.current) resizeObserver.observe(retentionChartRef1.current);
      if (retentionChartRef2.current) resizeObserver.observe(retentionChartRef2.current);
    }

    return () => {
      if (myChart1) myChart1.dispose();
      if (myChart2) myChart2.dispose();
      if (resizeObserver) resizeObserver.disconnect();
    };
  }, [data.retention_data]);
  
  const getTableData = () => {
    const targetData = tsData?.target_app?.[activeTab] || [];
    const avgData = tsData?.market_average?.[activeTab] || [];
    const bestData = tsData?.market_best?.[activeTab] || [];
    
    return weeks.map((week: string, idx: number) => ({
      week,
      target: targetData[idx] || 0,
      average: avgData[idx] || 0,
      best: bestData[idx] || 0
    }));
  };
  
  const tableData = getTableData();
  const displayData = isClipped ? tableData.slice(-5) : tableData;
  
  return (
    <div className="w-full bg-white dark:bg-gray-800 p-6 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700" style={{ minHeight: '500px' }}>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-gray-900 dark:text-white">App Performance: {data.target_app_name || data.app_id || "Unknown App"}</h2>
        <div className="flex space-x-2">
          <button 
            onClick={() => setActiveTab('roas')}
            className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'roas' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
          >
            ROAS
          </button>
          <button 
            onClick={() => setActiveTab('installs')}
            className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'installs' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
          >
            Installs
          </button>
          <button 
            onClick={() => setActiveTab('cost')}
            className={`px-3 py-1 text-xs font-medium rounded-md ${activeTab === 'cost' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
          >
            Cost
          </button>
        </div>
      </div>
      
      {/* Insights Section */}
      {(data.ui_insights?.length > 0 || data.detailed_analysis) && (
        <div className="mb-6 bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/30 dark:to-indigo-900/30 p-5 rounded-xl border border-blue-100 dark:border-blue-800 shadow-sm backdrop-blur-sm">
          <div className="flex items-center mb-3">
            <span className="text-lg mr-2">💡</span>
            <h3 className="text-sm font-bold text-blue-900 dark:text-blue-300">Strategic Insights</h3>
          </div>
          {data.ui_insights?.length > 0 ? (
            <ul className="space-y-2">
              {data.ui_insights.map((insight: string, idx: number) => (
                <li key={idx} className="text-xs text-gray-700 dark:text-gray-200 flex items-start">
                  <span className="text-blue-500 mr-2">•</span>
                  <span>{renderMarkdown(insight)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="text-xs text-gray-700 dark:text-gray-200 whitespace-pre-wrap">
              {renderMarkdown(data.detailed_analysis)}
            </div>
          )}
        </div>
      )}
      
      <div ref={chartRef} style={{ width: '100%', height: '350px' }}></div>

      {/* Retention Chart Section */}
      {data.retention_data && (
        <div className="mt-8 border-t border-gray-200 dark:border-gray-700 pt-6 mb-6">
          <div className="flex items-center mb-4">
            <span className="text-lg mr-2">📊</span>
            <h3 className="text-sm font-bold text-gray-900 dark:text-white">IAA Video Retention Reports</h3>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-gray-800/40 p-4 rounded-xl border border-gray-100 dark:border-gray-800 shadow-sm">
              <div ref={retentionChartRef1} style={{ width: '100%', height: '320px' }}></div>
            </div>
            <div className="bg-white dark:bg-gray-800/40 p-4 rounded-xl border border-gray-100 dark:border-gray-800 shadow-sm">
              <div ref={retentionChartRef2} style={{ width: '100%', height: '320px' }}></div>
            </div>
          </div>
        </div>
      )}
      
      {/* Raw Data Section */}
      <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-4">
        <div className="flex justify-between items-center mb-2">
          <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-200">Raw Data ({activeTab.toUpperCase()})</h3>
          <button 
            onClick={() => setIsClipped(!isClipped)}
            className="text-xs text-blue-600 hover:text-blue-800 font-medium"
          >
            {isClipped ? `Show All (${tableData.length} weeks)` : 'Show Less'}
          </button>
        </div>
        
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
            <thead className="bg-gray-50 dark:bg-gray-900">
              <tr>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Week</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">{data.target_app_name || "Target"}</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Market Average</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">{data.best_app_name || "Market Best"}</th>
              </tr>
            </thead>
            <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
              {displayData.map((item: any, idx: number) => (
                <tr key={idx} className="hover:bg-gray-50 dark:hover:bg-gray-750">
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.week}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">
                    {typeof item.target === 'number' ? item.target.toFixed(activeTab === 'installs' ? 0 : 2) : item.target}
                  </td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">
                    {typeof item.average === 'number' ? item.average.toFixed(activeTab === 'installs' ? 0 : 2) : item.average}
                  </td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">
                    {typeof item.best === 'number' ? item.best.toFixed(activeTab === 'installs' ? 0 : 2) : item.best}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

// Custom Component for Duration Canvas Widget
const DurationCanvasWidget = ({ data }: { data: any }) => {
  const chartRef = useRef<HTMLDivElement>(null);
  const [activeMetric, setActiveMetric] = useState<'ipm' | 'roi'>('ipm');
  const [isClipped, setIsClipped] = useState(true);
  
  const renderMarkdown = (text: string) => {
    if (!text) return "";
    const parts = text.split(/(\*\*.*?\*\*)/g);
    return parts.map((part, index) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={index} className="font-bold text-blue-800 dark:text-blue-400">{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };
  
  const bucketOrder = [
    '1-10s', '10-20s', '20-30s', '30-40s', '40-50s', '50-60s',
    '1-2m', '2-3m', '3-4m', '4-5m', '5-6m', '6-7m', '7-8m', '8-9m', '9-10m',
    '>10m'
  ];
  
  const sortedData = [...data.data].sort((a, b) => {
    return bucketOrder.indexOf(a.duration_bucket) - bucketOrder.indexOf(b.duration_bucket);
  });
  
  const displayData = isClipped ? sortedData.slice(0, 5) : sortedData;
  
  const buckets = sortedData.map((d: any) => d.duration_bucket);
  const counts = sortedData.map((d: any) => d.video_count);
  const metricValues = sortedData.map((d: any) => activeMetric === 'ipm' ? d.avg_ipm : d.roi);
  
  useEffect(() => {
    if (chartRef.current && (window as any).echarts) {
      const echarts = (window as any).echarts;
      const myChart = echarts.init(chartRef.current, null, { renderer: 'svg' });
      
      const option = {
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' }
        },
        legend: {
          data: [activeMetric.toUpperCase(), 'Record Count'],
          bottom: 0
        },
        grid: {
          left: '3%',
          right: '4%',
          bottom: '15%',
          containLabel: true
        },
        xAxis: [
          {
            type: 'category',
            data: buckets,
            axisPointer: { type: 'shadow' }
          }
        ],
        yAxis: [
          {
            type: 'value',
            name: activeMetric.toUpperCase(),
            axisLabel: {
              formatter: '{value}'
            }
          },
          {
            type: 'value',
            name: 'Record Count',
            axisLabel: {
              formatter: '{value}'
            }
          }
        ],
        series: [
          {
            name: activeMetric.toUpperCase(),
            type: 'line',
            data: metricValues,
            color: activeMetric === 'ipm' ? '#3b82f6' : '#ec4899',
            smooth: true,
            label: {
              show: true,
              position: 'top',
              formatter: function(params: any) {
                return params.value.toFixed(2);
              }
            }
          },
          {
            name: 'Record Count',
            type: 'bar',
            yAxisIndex: 1,
            data: counts,
            color: '#06b6d4',
            barMaxWidth: 40
          }
        ]
      };
      
      myChart.setOption(option);
      
      const resizeObserver = new ResizeObserver(() => {
        myChart.resize();
      });
      if (chartRef.current) {
        resizeObserver.observe(chartRef.current);
      }
      
      return () => {
        myChart.dispose();
        resizeObserver.disconnect();
      };
    }
  }, [data, activeMetric, buckets, counts, metricValues]);
  
  return (
    <div className="w-full bg-white dark:bg-gray-800 p-6 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700" style={{ minHeight: '500px' }}>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-bold text-gray-900 dark:text-white">{activeMetric.toUpperCase()} by Video Duration</h2>
        <div className="flex space-x-2">
          <button 
            onClick={() => setActiveMetric('ipm')}
            className={`px-3 py-1 text-xs font-medium rounded-md ${activeMetric === 'ipm' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
          >
            IPM
          </button>
          <button 
            onClick={() => setActiveMetric('roi')}
            className={`px-3 py-1 text-xs font-medium rounded-md ${activeMetric === 'roi' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'}`}
          >
            ROI
          </button>
        </div>
      </div>
      
      <div ref={chartRef} style={{ width: '100%', height: '400px' }}></div>
      
      {/* Insights Section */}
      {data.ui_insights?.length > 0 && (
        <div className="mt-4 bg-gradient-to-br from-blue-50 to-indigo-50 dark:from-blue-900/30 dark:to-indigo-900/30 p-5 rounded-xl border border-blue-100 dark:border-blue-800 shadow-sm backdrop-blur-sm">
          <div className="flex items-center mb-3">
            <span className="text-lg mr-2">💡</span>
            <h3 className="text-sm font-bold text-blue-900 dark:text-blue-300">Strategic Insights</h3>
          </div>
          <ul className="space-y-2">
            {data.ui_insights.map((insight: string, idx: number) => (
              <li key={idx} className="text-xs text-gray-700 dark:text-gray-200 flex items-start">
                <span className="text-blue-500 mr-2">•</span>
                <span>{renderMarkdown(insight)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      
      {/* Raw Data Table */}
      <div className="mt-6 border-t border-gray-200 dark:border-gray-700 pt-4">
        <div className="flex justify-between items-center mb-2">
          <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-200">Raw Data</h3>
        </div>
        
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
            <thead className="bg-gray-50 dark:bg-gray-900">
              <tr>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Duration</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Video Count</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Total Cost</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Total Installs</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Avg IPM</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">ROI</th>
              </tr>
            </thead>
            <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
              {displayData.map((item: any, idx: number) => (
                <tr key={idx} className="hover:bg-gray-50 dark:hover:bg-gray-750">
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.duration_bucket}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.video_count}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">${item.total_cost.toFixed(2)}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.total_installs}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.avg_ipm.toFixed(2)}</td>
                  <td className="px-4 py-2 whitespace-nowrap text-xs text-gray-600 dark:text-gray-300">{item.roi.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        
        {sortedData.length > 5 && (
          <div className="mt-2 flex justify-center">
            <button 
              onClick={() => setIsClipped(!isClipped)}
              className="text-xs text-blue-600 hover:text-blue-800 font-medium"
            >
              {isClipped ? `Show More (${sortedData.length - 5} more)` : 'Show Less'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default function CopilotKitPage() {
  const [themeColor, setThemeColor] = useState("#6366f1");
  const [user, setUser] = useState<{ name: string, email: string, picture: string } | null>(null);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const { threadId, setThreadId } = useContext(ThreadContext);
  const [newSessionCounter, setNewSessionCounter] = useState(0);
  const [customThreads, setCustomThreads] = useState<any[]>([]);
  const [sessionVirtualThreads, setSessionVirtualThreads] = useState<any[]>([]);

  // Track virtual empty chats created in the current session
  useEffect(() => {
    if (threadId) {
      setSessionVirtualThreads((prev) => {
        const existsInCustom = customThreads.some((t) => t.id === threadId);
        const existsInVirtual = prev.some((t) => t.id === threadId);
        if (!existsInCustom && !existsInVirtual) {
          return [
            {
              id: threadId,
              title: "New Chat",
              updated_at: new Date().toISOString(),
            },
            ...prev,
          ];
        }
        return prev;
      });
    }
  }, [threadId, customThreads]);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem("user_profile");
      if (saved) {
        try {
          const sessionData = JSON.parse(saved);
          if (sessionData && sessionData.expiresAt && Date.now() > sessionData.expiresAt) {
            // Session expired! Securely wipe the profile cache and fallback cookies
            console.log("Google SSO session expired. Cleared cache.");
            localStorage.removeItem("user_profile");
            document.cookie = "local_user_email=; path=/; expires=Thu, 01 Jan 1970 00:00:00 UTC;";
            setUser(null);
          } else if (sessionData && sessionData.value) {
            setUser(sessionData.value);
          }
        } catch (e) {
          console.error("Failed to load saved user profile:", e);
        }
      }
    }
  }, []);

  const match = typeof document !== 'undefined' ? document.cookie.match(new RegExp('(^| )local_user_email=([^;]+)')) : null;
  const initialUserEmail = user?.email || (match ? match[2] : "anonymous");

  const { state, setState } = useCoAgent<any>({
    name: "my_agent",
    initialState: { user_id: initialUserEmail, canvasWidgets: [], _ag_ui_thread_id: threadId },
  });

  const canvasWidgets = state.canvasWidgets || [];
  const setCanvasWidgets = (updater: any) => {
    setState((prev: any) => {
      const nextWidgets = typeof updater === 'function' ? updater(prev.canvasWidgets || []) : updater;
      return {
        ...prev,
        canvasWidgets: nextWidgets,
        _ag_ui_thread_id: threadId,
      };
    });
  };

  // CRITICAL SYNC: Force-align CoAgent state _ag_ui_thread_id to active context threadId on thread switch
  useEffect(() => {
    if (threadId && state._ag_ui_thread_id !== threadId) {
      console.log(" [FRONTEND SYNC] Aligning CoAgent state thread ID to active context:", threadId);
      setState((prev: any) => ({
        ...prev,
        _ag_ui_thread_id: threadId
      }));
    }
  }, [threadId, state._ag_ui_thread_id, setState]);

  useEffect(() => {
    console.log(" [FRONTEND PAGE] Active Thread ID from context:", threadId);
    console.log(" [FRONTEND PAGE] CoAgent state __events__ length:", state.__events__?.length || 0);
    console.log(" [FRONTEND PAGE] CoAgent state thread ID:", state._ag_ui_thread_id);
  }, [threadId, state._ag_ui_thread_id, state.__events__]);

  useEffect(() => {
    const interval = setInterval(() => {
      console.log(" [FRONTEND LOG PERIODIC] Active Context threadId:", threadId, "CoAgent state threadId:", state._ag_ui_thread_id);
    }, 4000);
    return () => clearInterval(interval);
  }, [threadId, state._ag_ui_thread_id]);


  // 🪁 Frontend Actions: https://docs.copilotkit.ai/adk/frontend-actions
  useFrontendTool({
    name: "setThemeColor",
    parameters: [
      {
        name: "themeColor",
        description: "The theme color to set. Make sure to pick nice colors.",
        required: true,
      },
    ],
    handler({ themeColor }) {
      setThemeColor(themeColor);
    },
  });

  const CustomUserMessage = (props: any) => {
    const content = props.message?.content || "";
    return (
      <div className="flex items-start space-x-2 my-2 justify-end px-4">
        <div className="bg-blue-500 text-white p-2 rounded-lg max-w-[70%]">
          <p className="text-sm">{content}</p>
        </div>
        {user ? (
          <img src={user.picture} alt={user.name} className="w-6 h-6 rounded-full mt-1" />
        ) : (
          <div className="w-6 h-6 bg-gray-300 dark:bg-gray-600 rounded-full mt-1 flex items-center justify-center text-xs text-white font-bold">
            U
          </div>
        )}
      </div>
    );
  };

  const dynamicSuggestions = useMemo(() => [
    {
      title: "US Video Trends",
      message: "What's the top video trends in United States?",
    },
    {
      title: "Global Trends",
      message: "What are the trending videos in each country?",
    },
    {
      title: "App Performance",
      message: "Help me analyze the performance of my client app.",
    },
    {
      title: "Creative Insights",
      message: "What creative attributes drive the highest installs?",
    },
    {
      title: "Generate Executive Report",
      message: "Generate and compile an executive marketing report PDF including my visual charts",
    },
  ], []);

  return (
    <CanvasContext.Provider value={{ canvasWidgets, setCanvasWidgets }}>
      <Script 
        src="https://accounts.google.com/gsi/client" 
        strategy="afterInteractive" 
      />
      <main
        style={
          { "--copilot-kit-primary-color": themeColor } as CopilotKitCSSProperties
        }
      >
        <CopilotSidebar
          disableSystemMessage={true}
          clickOutsideToClose={false}
          defaultOpen={true}
          labels={{
            title: "AI Copilot",
            initial: "👋 Hi, there! I am DramaIQ. How can I help you today?",
          }}
          suggestions={dynamicSuggestions}
          UserMessage={CustomUserMessage}
        >
          <YourMainContent 
            themeColor={themeColor} 
            user={user} 
            setUser={setUser} 
            onNewSession={() => {
              setNewSessionCounter(p => p + 1);
            }} 
            state={state}
            setState={setState}
            customThreads={customThreads}
            setCustomThreads={setCustomThreads}
            sessionVirtualThreads={sessionVirtualThreads}
            setSessionVirtualThreads={setSessionVirtualThreads}
          />
        </CopilotSidebar>
      </main>
    </CanvasContext.Provider>
  );
}

function YourMainContent({ 
  themeColor, 
  user, 
  setUser, 
  onNewSession,
  state,
  setState,
  customThreads,
  setCustomThreads,
  sessionVirtualThreads,
  setSessionVirtualThreads
}: { 
  themeColor: string, 
  user: any, 
  setUser: any, 
  onNewSession: () => void,
  state: any,
  setState: any,
  customThreads: any[],
  setCustomThreads: React.Dispatch<React.SetStateAction<any[]>>,
  sessionVirtualThreads: any[],
  setSessionVirtualThreads: React.Dispatch<React.SetStateAction<any[]>>
}) {
  const [isAccountCardOpen, setIsAccountCardOpen] = useState(false);
  const { threadId, setThreadId } = useContext(ThreadContext);
  const lastLoadedThreadRef = useRef<string | null>(null);
  const { agent } = useAgent({ agentId: "my_agent" });
  const match = typeof document !== 'undefined' ? document.cookie.match(new RegExp('(^| )local_user_email=([^;]+)')) : null;
  const currentUserEmail = user?.email || (match ? match[2] : "anonymous");
  const { canvasWidgets, setCanvasWidgets } = useContext(CanvasContext);
  const [isHistoryLoading, setIsHistoryLoading] = useState(false);
  const { open: isCopilotOpen, setOpen } = useChatContext();
  const [isHistoryBarCollapsed, setIsHistoryBarCollapsed] = useState(false);
  const [isReportOpen, setIsReportOpen] = useState(false);
  const sidebarStatesRef = useRef<{ historyCollapsed: boolean; copilotOpen: boolean } | null>(null);
  useEffect(() => {
    const renderGoogleButton = () => {
      if (typeof window !== 'undefined' && (window as any).google) {
        const google = (window as any).google;
        google.accounts.id.initialize({
          client_id: "333556995184-tb8s2367qtl7momh8ga2vvomenusctlr.apps.googleusercontent.com",
          callback: (response: any) => {
            const payload = JSON.parse(atob(response.credential.split('.')[1]));
            const profile = {
              name: payload.name,
              email: payload.email,
              picture: payload.picture
            };
            setUser(profile);
            if (typeof window !== 'undefined') {
              const sessionData = {
                value: profile,
                expiresAt: Date.now() + 1 * 60 * 60 * 1000 // 1 hour TTL expiration
              };
              localStorage.setItem("user_profile", JSON.stringify(sessionData));
            }
            // Set local cookie for CopilotKit history fallback
            document.cookie = `local_user_email=${payload.email}; path=/; max-age=31536000`;
          }
        });

        const buttonDiv = document.getElementById("google-login-button");
        if (buttonDiv) {
          google.accounts.id.renderButton(
            buttonDiv,
            { theme: "outline", size: "large" }
          );
        }
      }
    };

    if (!user) {
      renderGoogleButton();
      // Add a small polling fallback in case the script finishes loading slightly after mount
      const interval = setInterval(() => {
        if ((window as any).google) {
          renderGoogleButton();
          clearInterval(interval);
        }
      }, 500);
      return () => clearInterval(interval);
    }
  }, [user, setUser]);



  useEffect(() => {
    const fetchThreads = async () => {
      if (user?.email) {
        try {
          const res = await fetch(`/api/threads?user_id=${encodeURIComponent(user.email)}`);
          const data = await res.json();
          setCustomThreads(Array.isArray(data) ? data : []);
        } catch (e) {
          console.error("Failed to fetch threads:", e);
          setCustomThreads([]);
        }
      } else {
        // Restoring anonymous threads from localStorage
        if (typeof window !== 'undefined') {
          const saved = localStorage.getItem("anonymous_threads");
          if (saved) {
            try {
              setCustomThreads(JSON.parse(saved));
            } catch (e) {
              setCustomThreads([]);
            }
          } else {
            setCustomThreads([]);
          }
        }
      }
    };
    fetchThreads();
  }, [user, threadId]);

  useEffect(() => {
    const shouldFetch = threadId && agent && lastLoadedThreadRef.current !== threadId;
    
    if (shouldFetch) {
      // Synchronously clear previous messages immediately to avoid visual history leak
      agent.setMessages([]);
      
      // Synchronously clear previous canvas widgets immediately to avoid visual charts leak
      setCanvasWidgets([]);
      
      // Instantly collapse sidebar to ensure no visual stale history leak is visible
      try {
        setOpen(false);
      } catch (e) {
        console.warn("Failed to collapse sidebar:", e);
      }
    }

    // Guard flag to prevent race conditions when switching threads rapidly
    let active = true;

    const fetchHistory = async () => {
      // Only fetch if the threadId is valid, the agent is ready, and the thread hasn't been successfully fetched yet
      if (shouldFetch) {
        // Mark as loaded synchronously to block any concurrent in-flight renders from starting duplicate fetches!
        lastLoadedThreadRef.current = threadId;
        
        setIsHistoryLoading(true);
        try {
          console.log(`Fetching history for thread: ${threadId}`);
          const res = await fetch(`/api/history?thread_id=${encodeURIComponent(threadId)}`);
          const responseData = await res.json();
          
          if (!active) return; // Discard stale async response
          
          const eventsList = responseData.events || [];
          const messages = Array.isArray(eventsList)
            ? eventsList
                .map((event: any) => {
                  const parts = event.content?.parts || [];
                  
                  // 1. Check if it's a function call (assistant message with tool calls)
                  const hasFunctionCall = parts.some((p: any) => p.function_call);
                  if (hasFunctionCall) {
                    const fcPart = parts.find((p: any) => p.function_call);
                    const fc = fcPart.function_call;
                    return {
                      id: event.id || Math.random().toString(),
                      role: "assistant",
                      content: "",
                      toolCalls: [
                        {
                          id: fc.id,
                          type: "function",
                          function: {
                            name: fc.name,
                            arguments: JSON.stringify(fc.args || {}),
                          }
                        }
                      ]
                    };
                  }
                  
                  // 2. Check if it's a function response (tool output message)
                  const hasFunctionResponse = parts.some((p: any) => p.function_response);
                  if (hasFunctionResponse) {
                    const frPart = parts.find((p: any) => p.function_response);
                    const fr = frPart.function_response;
                    
                    // Extract result string or serialize response
                    let resultText = "";
                    if (fr.response && typeof fr.response === 'object') {
                      resultText = fr.response.result || JSON.stringify(fr.response);
                    } else {
                      resultText = fr.response || "";
                    }

                    return {
                      id: event.id || Math.random().toString(),
                      role: "tool",
                      name: fr.name,
                      toolCallId: fr.id,
                      tool_call_id: fr.id,
                      content: resultText,
                    };
                  }
                  
                  // 3. Default to plain text message if it has non-empty text content
                  const text = parts.map((p: any) => p.text || "").join("");
                  if (text.trim().length > 0) {
                    return {
                      id: event.id || Math.random().toString(),
                      role: event.author === "user" ? "user" : "assistant",
                      content: text,
                    };
                  }
                  
                  return null;
                })
                .filter(Boolean) as any[]
            : [];
          
          agent.setMessages(messages);
          
          // Dynamically restore the frontend CoAgent state on thread switch!
          if (responseData.state && Object.keys(responseData.state).length > 0) {
            console.log(" [FRONTEND HISTORY] Restoring CoAgent state dynamically:", responseData.state);
            // CRITICAL SYNC: Align state _ag_ui_thread_id with the active context threadId prop!
            const syncedState = {
              ...responseData.state,
              _ag_ui_thread_id: threadId
            };
            setState(syncedState);
          } else {
            console.log(" [FRONTEND HISTORY] No saved state found, resetting co-agent state to clean defaults.");
            setState({
              user_id: currentUserEmail,
              canvasWidgets: [],
              _ag_ui_thread_id: threadId
            });
          }
        } catch (e) {
          console.error("Failed to fetch history:", e);
          // Reset on failure to allow retries
          if (active) {
            lastLoadedThreadRef.current = null;
          }
        } finally {
          // Unconditionally disable loading screen to prevent StrictMode dual-mount freezes
          setIsHistoryLoading(false);
          
          if (active) {
            // Delay expanding the sidebar by 250ms to allow state/DOM propagation
            setTimeout(() => {
              try {
                setOpen(true);
              } catch (e) {}
            }, 250);
          }
        }
      }
    };
    fetchHistory();

    return () => {
      active = false; // Cancel state updates from in-flight async fetch on thread switch
    };
  }, [threadId, agent]);

  useEffect(() => {
    const triggerSummarization = async () => {
      const messages = agent?.messages || [];
      const messageCount = messages.length;
      
      // Check if this thread already has an established title in the sidebar list
      const activeThread = customThreads.find(t => t.id === threadId);
      const hasExistingTitle = activeThread?.title && activeThread.title !== "New Chat";
      
      // Only summarize early in the conversation (first 2 user messages / 2-4 total messages)
      // and strictly if no title exists in both co-agent state and sidebar list!
      if (messageCount >= 2 && messageCount <= 4 && !state.title && !hasExistingTitle && threadId) {
        try {
          console.log("Auto-summarizing conversation thread history...");
          
          const formattedMessages = messages.map(m => ({
            role: m.role,
            content: typeof m.content === 'string' ? m.content : (m.content && 'text' in m.content ? m.content.text : '')
          }));

          const res = await fetch("/api/threads/summarize", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ messages: formattedMessages })
          });

          if (res.ok) {
            const data = await res.json();
            if (data.title) {
              console.log(`Persisting Gemini summarized title: "${data.title}"`);
              setState((prev: any) => ({
                ...prev,
                title: data.title,
                _ag_ui_thread_id: threadId
              }));
              
              // Instantly update local threads state so changes render dynamically in 0ms
              setCustomThreads((prevThreads) => 
                prevThreads.map((t) => t.id === threadId ? { ...t, title: data.title } : t)
              );

              // Asynchronously persist title directly inside PostgreSQL database
              fetch("/api/threads", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ thread_id: threadId, title: data.title })
              }).catch(err => console.error("Failed to save title to Postgres:", err));

              // If anonymous, also update the title inside localStorage anonymous_threads list
              if (!user) {
                setCustomThreads((prevThreads) => {
                  const next = prevThreads.map((t) => t.id === threadId ? { ...t, title: data.title } : t);
                  if (typeof window !== 'undefined') {
                    localStorage.setItem("anonymous_threads", JSON.stringify(next));
                  }
                  return next;
                });
              }
            }
          }
        } catch (e) {
          console.error("Failed to summarize conversation:", e);
        }
      }
    };
    
    triggerSummarization();
  }, [agent?.messages, state.title, threadId, setState]);



  // 🪁 Generative UI for ads_query_tool
  useRenderToolCall(
    {
      name: "ads_query_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>🔍 Querying BigQuery database...</span>
            </div>
          );
        }
        return null;
      },
    },
    [],
  );

  // 🪁 Generative UI for ads_analysis_tool
  useRenderToolCall(
    {
      name: "ads_analysis_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>🧠 Running AI analysis...</span>
            </div>
          );
        }
        return null;
      },
    },
    [],
  );

  //🪁 Generative UI for trend_workflow_tool
  useRenderToolCall(
    {
      name: "trend_workflow_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>{state.trend_status || `🕵️‍♂️ Hunting for ${args.country || 'selected region'} trends...`}</span>
            </div>
          );
        }
        try {
          let data = result;
          if (typeof result === 'string') {
            try {
              data = JSON.parse(result);
            } catch (e) {
              data = result;
            }
          } else if (result && typeof result === 'object' && 'result' in result) {
            try {
              data = JSON.parse(result.result);
            } catch (e) {
              data = result.result;
            }
          }
          
          console.log("Trend Tool Result Data:", data);

          if (data && typeof data === 'object' && data.type === 'trend_analysis') {
            return <TrendCard data={data} />;
          }
          
          if (typeof data === 'string' && data.includes("Analysis failed")) {
            return (
              <div className="bg-red-50 dark:bg-red-900/20 p-4 rounded-xl border border-red-200 dark:border-red-800/30 my-2">
                <div className="flex items-center space-x-2 text-red-800 dark:text-red-300 mb-2">
                  <span>⚠️</span>
                  <span className="font-semibold">System is busy try again later</span>
                </div>
                <p className="text-xs text-red-700 dark:text-red-200 mb-3">{data}</p>
                <button 
                  onClick={() => {
                    alert("Please type 'retry' or ask the agent to try again.");
                  }}
                  className="px-3 py-1.5 text-xs font-medium bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
                >
                  Try Again
                </button>
              </div>
            );
          }
        } catch (e) {
          return <div className="text-red-500 text-xs">Error rendering result.</div>;
        }
        return null;
      },
    },
    [canvasWidgets, state],
  );

  // 🪁 Generative UI for trend_deep_dive_tool
  useRenderToolCall(
    {
      name: "trend_deep_dive_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>{state.trend_status || `🔍 Deep diving into trends...`}</span>
            </div>
          );
        }
        try {
          let data = result;
          if (typeof result === 'string') {
            try {
              data = JSON.parse(result);
            } catch (e) {
              data = result;
            }
          } else if (result && typeof result === 'object' && 'result' in result) {
            try {
              data = JSON.parse(result.result);
            } catch (e) {
              data = result.result;
            }
          }
          
          console.log("Deep Dive Tool Result Data:", data);

          if (data && typeof data === 'object' && data.type === 'trend_deep_dive') {
            return <TrendDeepDiveCard data={data} />;
          }
          
          if (typeof data === 'string' && data.includes("Analysis failed")) {
            return (
              <div className="bg-red-50 dark:bg-red-900/20 p-4 rounded-xl border border-red-200 dark:border-red-800/30 my-2">
                <div className="flex items-center space-x-2 text-red-800 dark:text-red-300 mb-2">
                  <span>⚠️</span>
                  <span className="font-semibold">System is busy try again later</span>
                </div>
                <p className="text-xs text-red-700 dark:text-red-200 mb-3">{data}</p>
                <button 
                  onClick={() => {
                    alert("Please type 'retry' or ask the agent to try again.");
                  }}
                  className="px-3 py-1.5 text-xs font-medium bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
                >
                  Try Again
                </button>
              </div>
            );
          }
        } catch (e) {
          return <div className="text-red-500 text-xs">Error rendering result.</div>;
        }
        return null;
      },
    },
    [canvasWidgets, state],
  );

  // 🪁 Generative UI for app_lookup_tool
  useRenderToolCall(
    {
      name: "app_lookup_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>🔍 Looking up app '{args.app_name}'...</span>
            </div>
          );
        }
        return null;
      },
    },
    [],
  );

  // 🪁 Generative UI for app_performance_workflow_tool
  useRenderToolCall(
    {
      name: "app_performance_workflow_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>{state.app_performance_status || `📊 Analyzing performance for ${args.app_id}...`}</span>
            </div>
          );
        }
        try {
          let data = result;
          if (typeof result === 'string') {
            try {
              data = JSON.parse(result);
            } catch (e) {
              data = result;
            }
          } else if (result && typeof result === 'object' && 'result' in result) {
            try {
              data = JSON.parse(result.result);
            } catch (e) {
              data = result.result;
            }
          }
          
          if (data && typeof data === 'object' && data.type === 'app_performance_analysis') {
            return <AppPerformanceCard data={data} />;
          }
        } catch (e) {
          return <div className="text-red-500 text-xs">Error rendering result.</div>;
        }
        return null;
      },
    },
    [state],
  );

  // 🪁 Generative UI for duration_workflow_tool
  useRenderToolCall(
    {
      name: "duration_workflow_tool",
      render: ({ args, result }) => {
        if (!result) {
          return (
            <div className="flex items-center space-x-2 text-xs text-gray-500 p-2 bg-gray-50 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 my-1">
              <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
              <span>📊 Analyzing duration performance...</span>
            </div>
          );
        }
        try {
          let data = result;
          if (typeof result === 'string') {
            try {
              data = JSON.parse(result);
            } catch (e) {
              data = result;
            }
          } else if (result && typeof result === 'object' && 'result' in result) {
            try {
              data = JSON.parse(result.result);
            } catch (e) {
              data = result.result;
            }
          }
          
          if (data && typeof data === 'object' && data.type === 'duration_analysis') {
            return <DurationCard data={data} />;
          }
        } catch (e) {
          return <div className="text-red-500 text-xs">Error rendering result.</div>;
        }
        return null;
      },
    },
    [],
  );

  // Dynamically construct the sidebar chats list, merging active in-session virtual threads with saved Postgres threads
  // This guarantees empty "New Chat" threads created in the current session remain persistent until browser disconnect!
  const activeVirtualThreads = sessionVirtualThreads.filter(
    (vt) => !customThreads.some((t) => t.id === vt.id)
  );
  const renderedThreads = [...activeVirtualThreads, ...customThreads];

  return (
    <div id="main-app-layout" className="flex-1 flex bg-gray-100 dark:bg-gray-900 h-screen relative overflow-hidden">
      
      {/* 1. Left Thread History Sidebar Panel (Exposed Always!) */}
      <div 
        className={`border-r border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 flex flex-col h-screen sticky top-0 z-20 select-none transition-all duration-300 ease-in-out no-print ${
          isHistoryBarCollapsed ? "w-0 opacity-0 pointer-events-none overflow-hidden" : "w-64 opacity-100"
        }`}
      >
        {/* Top Sidebar Action Row */}
        <div className="p-4 border-b border-gray-100 dark:border-gray-900 flex items-center space-x-2 justify-between">
          <button
            onClick={() => {
              // Smart New Session detection: see if there's already an empty thread in the sidebar list
              const existingEmptyThread = renderedThreads.find((t) => t.title === "New Chat" && t.id !== threadId);
              
              if (existingEmptyThread) {
                console.log("Navigating to existing empty thread session...", existingEmptyThread.id);
                const targetId = existingEmptyThread.id;
                const currentIsoString = new Date().toISOString();
                
                // Reset all active session states
                agent?.setMessages([]);
                setCanvasWidgets([]);
                setState({
                  user_id: user?.email || "anonymous",
                  canvasWidgets: [],
                  _ag_ui_thread_id: targetId,
                });
                
                // Switch active view thread
                setThreadId(targetId);
                onNewSession();
                
                // Bubble the empty thread to the top of lists by updating updated_at and prepending it
                setSessionVirtualThreads((prev) => {
                  const match = prev.find((t) => t.id === targetId);
                  if (match) {
                    return [{ ...match, updated_at: currentIsoString }, ...prev.filter((t) => t.id !== targetId)];
                  }
                  return prev;
                });
                
                setCustomThreads((prev) => {
                  const match = prev.find((t) => t.id === targetId);
                  const next = match
                    ? [{ ...match, updated_at: currentIsoString }, ...prev.filter((t) => t.id !== targetId)]
                    : prev;
                  if (!user && typeof window !== 'undefined') {
                    localStorage.setItem("anonymous_threads", JSON.stringify(next));
                  }
                  return next;
                });
              } else {
                console.log("Initializing brand new thread session...");
                const newId = window.crypto.randomUUID();
                
                // Synchronously reset all states to prevent stale/corrupt session leakage
                agent?.setMessages([]);
                setCanvasWidgets([]);
                setState({
                  user_id: user?.email || "anonymous",
                  canvasWidgets: [],
                  _ag_ui_thread_id: newId,
                });
                
                setThreadId(newId);
                onNewSession();
                
                if (!user) {
                  // If anonymous user, immediately append a virtual "New Chat" record to local list
                  const newThread = {
                    id: newId,
                    title: "New Chat",
                    updated_at: new Date().toISOString()
                  };
                  setCustomThreads((prev) => {
                    const next = [newThread, ...prev.filter((t) => t.id !== newId)];
                    if (typeof window !== 'undefined') {
                      localStorage.setItem("anonymous_threads", JSON.stringify(next));
                    }
                    return next;
                  });
                }
              }
            }}
            className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white shadow-md hover:shadow-lg flex items-center justify-center space-x-2 transition-all duration-200 hover:scale-[1.01] active:scale-[0.99]"
          >
            <span>➕</span>
            <span className="whitespace-nowrap">New Chat</span>
          </button>
          
          {/* Sleek Collapse Button */}
          <button
            onClick={() => setIsHistoryBarCollapsed(true)}
            className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-xl text-gray-455 hover:text-gray-700 border border-gray-200 dark:border-gray-800/60 hover:border-gray-300 dark:hover:border-gray-700 flex items-center justify-center transition-all duration-150 shadow-sm"
            title="Collapse sidebar"
          >
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={2.5} stroke="currentColor" className="w-3.5 h-3.5">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5" />
            </svg>
          </button>
        </div>

        {/* Conversation History List */}
        <div className="flex-1 overflow-y-auto px-2 pb-4 space-y-1 overflow-x-hidden scrollbar-none">
          {renderedThreads.map((thread) => {
            const isActive = threadId === thread.id;
            return (
              <div
                key={thread.id}
                className={`group flex items-center justify-between w-full px-3 py-2 rounded-xl text-xs font-medium transition-all duration-150 cursor-pointer ${
                  isActive
                    ? "bg-blue-50 text-blue-600 dark:bg-blue-900/20 dark:text-blue-400"
                    : "text-gray-600 hover:bg-gray-50 dark:text-gray-400 dark:hover:bg-gray-900"
                }`}
                onClick={() => {
                  // Synchronously reset all states to prevent stale/corrupt session leakage
                  agent?.setMessages([]);
                  setCanvasWidgets([]);
                  setState({
                    user_id: user?.email || "anonymous",
                    canvasWidgets: [],
                    _ag_ui_thread_id: thread.id,
                  });
                  setThreadId(thread.id);
                }}
              >
                <div className="flex-1 min-w-0 flex flex-col items-start text-left">
                  <span className="truncate w-full pr-2 font-semibold" suppressHydrationWarning>
                    {thread.title || formatThreadDate(thread.updated_at)}
                  </span>
                  {thread.title && (
                    <span className="text-3xs text-gray-400 dark:text-gray-500 mt-0.5" suppressHydrationWarning>
                      {formatThreadDate(thread.updated_at)}
                    </span>
                  )}
                </div>
                
                {/* Dynamic Hover Delete Button */}
                <button
                  onClick={async (e) => {
                    e.stopPropagation();
                    if (confirm("Delete this conversation? This cannot be undone.")) {
                      if (user) {
                        // Logged In: delete from Postgres DB via endpoint proxy
                        try {
                          const res = await fetch(`/api/threads?thread_id=${encodeURIComponent(thread.id)}`, {
                            method: "DELETE"
                          });
                          if (res.ok) {
                            const remainingCustom = customThreads.filter(t => t.id !== thread.id);
                            const remainingVirtual = sessionVirtualThreads.filter(t => t.id !== thread.id);
                            
                            setCustomThreads(remainingCustom);
                            setSessionVirtualThreads(remainingVirtual);

                            // If we deleted the active thread, switch back to an existing empty (virtual) thread first if available
                            if (isActive) {
                              if (remainingVirtual.length > 0) {
                                setThreadId(remainingVirtual[0].id);
                              } else if (remainingCustom.length > 0) {
                                setThreadId(remainingCustom[0].id);
                              } else {
                                if (typeof window !== 'undefined') {
                                  setThreadId(window.crypto.randomUUID());
                                }
                                onNewSession();
                              }
                            }
                          }
                        } catch (err) {
                          console.error("Failed to delete thread:", err);
                        }
                      } else {
                        // Anonymous: delete from localStorage list only!
                        const remainingCustom = customThreads.filter((t) => t.id !== thread.id);
                        const remainingVirtual = sessionVirtualThreads.filter(t => t.id !== thread.id);
                        
                        setCustomThreads(remainingCustom);
                        setSessionVirtualThreads(remainingVirtual);
                        
                        if (typeof window !== 'undefined') {
                          localStorage.setItem("anonymous_threads", JSON.stringify(remainingCustom));
                        }

                        // If we deleted the active thread, switch back to an existing empty (virtual) thread first if available
                        if (isActive) {
                          if (remainingVirtual.length > 0) {
                            setThreadId(remainingVirtual[0].id);
                          } else if (remainingCustom.length > 0) {
                            setThreadId(remainingCustom[0].id);
                          } else {
                            if (typeof window !== 'undefined') {
                              setThreadId(window.crypto.randomUUID());
                            }
                            onNewSession();
                          }
                        }
                      }
                    }
                  }}
                  className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 px-1 transition-opacity duration-150"
                  title="Delete conversation"
                >
                  ✕
                </button>
              </div>
            );
          })}
        </div>
        
        {/* Sales-Friendly Cloud Sync Upgrade Banner Card */}
        {!user && (
          <div className="p-3 m-3 rounded-xl bg-gray-50/60 dark:bg-gray-900/40 border border-gray-100 dark:border-gray-900 text-center no-print select-none transition-all duration-150 hover:border-gray-200/80 dark:hover:border-gray-800/80">
            <span className="text-xs text-gray-500 dark:text-gray-400 font-medium tracking-tight">
              <span 
                onClick={() => {
                  // 1. Programmatically trigger the Google GSI login chooser prompt
                  if (typeof window !== 'undefined' && (window as any).google) {
                    try {
                      const google = (window as any).google;
                      google.accounts.id.prompt();
                    } catch (e) {
                      console.error("Failed to trigger programmatic Google GSI prompt:", e);
                    }
                  }
                  
                  // 2. Visual Fallback: Smoothly scroll and bounce-animate the Google Button in the header
                  const loginButton = document.getElementById("google-login-button");
                  if (loginButton) {
                    loginButton.scrollIntoView({ behavior: "smooth" });
                    loginButton.classList.add("animate-bounce");
                    setTimeout(() => loginButton.classList.remove("animate-bounce"), 1500);
                  }
                }}
                className="text-blue-600 dark:text-blue-400 font-semibold hover:text-blue-700 dark:hover:text-blue-300 hover:underline cursor-pointer mr-1 transition-colors duration-150"
              >
                Sign in
              </span>
              to save your progress.
            </span>
          </div>
        )}
      </div>

      {/* 2. Main Canvas area */}
      <div className="flex-1 flex-col flex h-screen relative overflow-hidden no-print">
        {/* Glassmorphism Session Loading Transition */}
        {isHistoryLoading && (
          <div className="absolute inset-0 bg-white/40 dark:bg-gray-900/40 backdrop-blur-md flex flex-col justify-center items-center z-50 transition-all duration-300 animate-fadeIn">
            <div className="bg-white/85 dark:bg-gray-800/85 p-6 rounded-2xl shadow-2xl border border-white/20 dark:border-gray-700/30 flex flex-col items-center space-y-4 max-w-xs text-center backdrop-blur-lg transform scale-100 transition-transform">
              <div className="relative w-12 h-12">
                <div className="absolute inset-0 border-4 border-blue-500/20 rounded-full"></div>
                <div className="absolute inset-0 border-4 border-t-blue-500 rounded-full animate-spin"></div>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-200">Synchronizing Workspace</h3>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">Restoring charts and conversation history...</p>
              </div>
            </div>
          </div>
        )}

        {/* Header Area */}
        <div className="flex justify-between items-center py-1.5 px-3 bg-white/80 dark:bg-gray-800/80 backdrop-blur-md border-b border-gray-200 dark:border-gray-700 sticky top-0 z-10">
          <div className="flex items-center space-x-3">
            {/* Modern Expand sidebar toggle button */}
            {isHistoryBarCollapsed && (
              <button
                onClick={() => setIsHistoryBarCollapsed(false)}
                className="p-1.5 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg text-gray-500 dark:text-gray-400 hover:text-gray-700 border border-gray-200 dark:border-gray-800 flex items-center justify-center transition-colors mr-1 shadow-sm"
                title="Expand sidebar"
              >
                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={2.5} stroke="currentColor" className="w-4 h-4">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25H12" />
                </svg>
              </button>
            )}
            {/* Brand Logo in Main Canvas Header Permanently */}
            <div className="flex items-center">
              <div className="h-11 w-auto relative flex-shrink-0">
                <img src={logo.src} alt="DramaIQ" className="h-full w-auto object-contain" />
              </div>
            </div>
          </div>
          
          <div className="flex items-center space-x-4 relative">
            <div className={user ? 'hidden' : 'block'} id="google-login-button"></div>
            {user && (
              <>
                <button 
                  onClick={() => setIsAccountCardOpen(!isAccountCardOpen)}
                  className="w-8 h-8 rounded-full border-2 border-white dark:border-gray-800 shadow-sm hover:shadow-md transition-shadow focus:outline-none"
                >
                <img src={user.picture} alt={user.name} className="w-full h-full rounded-full" referrerPolicy="no-referrer" />
              </button>

              {isAccountCardOpen && (
                <div className="absolute right-0 top-10 w-80 bg-white dark:bg-gray-800 rounded-lg shadow-xl border border-gray-200 dark:border-gray-700 z-20 overflow-hidden">
                  {/* GCP Style Card */}
                  <div className="bg-yellow-50 dark:bg-yellow-900/20 p-3 text-xs text-gray-700 dark:text-gray-300 border-b border-gray-200 dark:border-gray-700">
                    This account is managed by google.com. <a href="#" className="text-blue-600 hover:underline">Learn more</a>
                  </div>
                  
                  <div className="p-6 flex flex-col items-center">
                    <div className="relative w-20 h-20 mb-3">
                      <img src={user.picture} alt={user.name} className="w-full h-full rounded-full border-2 border-white dark:border-gray-800 shadow-md" referrerPolicy="no-referrer" />
                    </div>
                    <span className="text-base font-bold text-gray-900 dark:text-white">{user.name}</span>
                    <span className="text-xs text-gray-500 dark:text-gray-400 mb-4">{user.email}</span>
                    
                    <button className="w-full py-2 bg-blue-600 text-white rounded-md text-sm font-medium hover:bg-blue-700 transition-colors mb-4">
                      Manage Account
                    </button>
                    
                    <div className="w-full border-t border-gray-200 dark:border-gray-700 pt-4 space-y-2">
                      <a href="#" className="flex items-center text-xs text-gray-700 dark:text-gray-300 hover:text-blue-600">
                        <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 15v2m0 0v2m0-2h2m-2 0h-2m-2-4h12M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"></path></svg>
                        Google Cloud Privacy
                      </a>
                      <a href="#" className="flex items-center text-xs text-gray-700 dark:text-gray-300 hover:text-blue-600">
                        <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path></svg>
                        Google Cloud Terms of Service
                      </a>
                    </div>
                  </div>
                  
                  <div className="bg-gray-50 dark:bg-gray-900/50 p-3 flex justify-between border-t border-gray-200 dark:border-gray-700">
                    <button className="px-4 py-1.5 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 rounded-md text-xs font-medium hover:bg-gray-100 dark:hover:bg-gray-800">
                      Add account
                    </button>
                    <button 
                      onClick={() => {
                        setUser(null);
                        if (typeof window !== 'undefined') {
                          localStorage.removeItem("user_profile");
                          document.cookie = "local_user_email=; path=/; expires=Thu, 01 Jan 1970 00:00:00 UTC;";
                          window.location.reload();
                        }
                        setIsAccountCardOpen(false);
                      }}
                      className="px-4 py-1.5 border border-gray-300 dark:border-gray-600 text-gray-700 dark:text-gray-300 rounded-md text-xs font-medium hover:bg-gray-100 dark:hover:bg-gray-800"
                    >
                      Sign out
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
      
      {/* Canvas Area */}
      <div className="flex-1 p-8 flex flex-col overflow-auto">
        {/* Your Charts */}
        <div className="flex-1 flex flex-col">
          <div className="flex justify-between items-center mb-3">
            <h2 className="text-xs font-bold text-gray-500 uppercase tracking-wider">Your Charts</h2>
            {state.reportData && (
              <button 
                onClick={() => {
                  sidebarStatesRef.current = {
                    historyCollapsed: isHistoryBarCollapsed,
                    copilotOpen: !!isCopilotOpen
                  };
                  setIsHistoryBarCollapsed(true);
                  setOpen(false);
                  setIsReportOpen(true);
                }}
                className="px-4 py-2 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white text-xs font-semibold rounded-xl shadow-md hover:shadow-lg transition-all duration-200 hover:scale-[1.02] active:scale-[0.98] flex items-center space-x-2"
              >
                <span className="relative flex h-2 w-2 flex-shrink-0">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                </span>
                <span>Open Executive PDF Report</span>
              </button>
            )}
          </div>
          
          {canvasWidgets.length > 0 ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {canvasWidgets.map((widget, index) => (
                <div key={`${widget.id}-${index}`} className={`bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6 relative ${(widget.type === 'app_performance' || widget.type === 'duration' || widget.type === 'trend_deep_dive' || widget.type === 'trend') ? 'lg:col-span-2' : ''}`}>
                  <button 
                    onClick={() => setCanvasWidgets(prev => prev.filter(w => w.id !== widget.id))}
                    className="absolute top-4 right-4 text-gray-400 hover:text-gray-500"
                  >
                    ✕
                  </button>
                  
                  {widget.type === 'iframe' ? (
                    <div className="w-full h-[400px]">
                      <iframe src={widget.url} className="w-full h-full rounded-lg" title="Full Dashboard" />
                    </div>
                  ) : widget.type === 'trend' ? (
                    <TrendCanvasWidget data={widget.data} />
                  ) : widget.type === 'app_performance' ? (
                    <AppPerformanceCanvasWidget data={widget.data} />
                  ) : widget.type === 'duration' ? (
                    <DurationCanvasWidget data={widget.data} />
                  ) : widget.type === 'trend_deep_dive' ? (
                    <TrendDeepDiveCanvasWidget data={widget.data} />
                  ) : null}
                </div>
              ))}
            </div>
          ) : (
            <div className="flex-1 flex justify-center items-center text-center text-gray-400">
              <div>
                <div className="w-12 h-12 bg-gray-200 dark:bg-gray-700 rounded-full flex items-center justify-center mx-auto mb-3">
                  📊
                </div>
                <p className="text-sm">No charts added yet. Ask the agent to generate data and click Add.</p>
              </div>
            </div>
          )}
        </div>
      </div>
      </div>

      {/* WYSIWYG Print Preview Modal */}
      {isReportOpen && state.reportData && (
        <div id="print-modal-container" className="fixed inset-0 bg-gray-950/80 backdrop-blur-md z-[60] overflow-y-auto flex flex-col">
          {/* Dynamic Print Styles */}
          <style dangerouslySetInnerHTML={{ __html: `
            /* Screen Styles for Preview */
            .print-page, .print-page * {
              font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "WenQuanYi Micro Hei", sans-serif !important;
            }

            .print-page {
              width: 210mm !important;
              height: 297mm !important;
              flex-shrink: 0 !important;
              box-sizing: border-box !important;
              padding: 25mm 20mm !important;
              display: flex !important;
              flex-direction: column !important;
              justify-content: flex-start !important;
              gap: 6mm !important;
              background: white !important;
              color: #111827 !important;
              position: relative !important;
              overflow: hidden !important;
              box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.3), 0 10px 10px -5px rgba(0, 0, 0, 0.3) !important;
              border-radius: 12px !important;
              margin-bottom: 32px !important;
            }

            .print-footer {
              position: absolute;
              bottom: 16mm;
              left: 20mm;
              right: 20mm;
              box-sizing: border-box;
              background: transparent;
            }

            @media print {
              html,
              body,
              main,
              #main-app-layout {
                height: auto !important;
                min-height: 0 !important;
                overflow: visible !important;
                position: static !important;
                display: block !important;
                margin: 0 !important;
                padding: 0 !important;
                border: none !important;
              }

              .no-print {
                display: none !important;
              }
              
              aside,
              .copilot-kit-sidebar,
              .copilotKitSidebar,
              .copilot-kit-drawer {
                display: none !important;
              }
              
              #print-modal-container {
                position: static !important;
                background: transparent !important;
                backdrop-filter: none !important;
                -webkit-backdrop-filter: none !important;
                overflow: visible !important;
                display: block !important;
                padding: 0 !important;
                margin: 0 !important;
                height: auto !important;
                width: auto !important;
              }
              
              #print-modal-viewport {
                padding: 0 !important;
                margin: 0 !important;
                background: transparent !important;
                display: block !important;
                overflow: visible !important;
                height: auto !important;
                width: auto !important;
              }
              
              @page {
                size: A4;
                margin: 0;
              }
              
              .print-page {
                width: 100% !important;
                height: 100vh !important;
                flex-shrink: 0 !important;
                page-break-after: always !important;
                break-after: always !important;
                box-sizing: border-box !important;
                padding: 25mm 20mm !important;
                display: flex !important;
                flex-direction: column !important;
                justify-content: flex-start !important;
                gap: 6mm !important;
                background: white !important;
                color: #111827 !important;
                position: relative !important;
                overflow: hidden !important;
                box-shadow: none !important;
                border-radius: 0 !important;
                border: none !important;
                -webkit-print-color-adjust: exact !important;
                print-color-adjust: exact !important;
              }

              .print-footer {
                position: absolute !important;
                bottom: 16mm !important;
                left: 20mm !important;
                right: 20mm !important;
                box-sizing: border-box !important;
                background: transparent !important;
              }
              
              .print-page:last-child {
                page-break-after: avoid !important;
                break-after: avoid !important;
              }
              
              * {
                -webkit-print-color-adjust: exact !important;
                print-color-adjust: exact !important;
              }
            }
          ` }} />

          {/* Glassmorphic Control Bar */}
          <div className="sticky top-0 left-0 right-0 h-16 bg-gray-900/90 border-b border-gray-800 backdrop-blur-md flex justify-between items-center px-8 z-50 no-print">
            <div className="flex items-center space-x-3">
              <span className="text-lg">📄</span>
              <div>
                <h1 className="text-sm font-bold text-white">Executive Report Preview</h1>
                <p className="text-3xs text-gray-400">Synthesized by DramaIQ AI Agent</p>
              </div>
            </div>
            
            <div className="flex items-center space-x-3">
              <button 
                onClick={() => {
                  // Force resize all active ECharts instances before opening print dialog
                  if ((window as any).echarts) {
                    try {
                      const echarts = (window as any).echarts;
                      const divs = document.querySelectorAll('div');
                      divs.forEach((div) => {
                        const instance = echarts.getInstanceByDom(div);
                        if (instance) {
                          instance.resize();
                        }
                      });
                    } catch (e) {
                      console.warn("Failed to resize ECharts before printing:", e);
                    }
                  }
                  setTimeout(() => {
                    window.print();
                  }, 150);
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg shadow-lg hover:shadow-blue-600/20 transition-all flex items-center space-x-1.5"
              >
                <span>🖨️</span>
                <span>Print / Save PDF</span>
              </button>
              
              <button 
                onClick={async () => {
                  if (confirm("Are you sure you want to reset and discard the current compiled report?")) {
                    // 1. Restore sidebar states
                    if (sidebarStatesRef.current) {
                      setIsHistoryBarCollapsed(sidebarStatesRef.current.historyCollapsed);
                      setOpen(sidebarStatesRef.current.copilotOpen);
                      sidebarStatesRef.current = null;
                    }
                    
                    // 2. Update local state instantly
                    setState((prev: any) => ({ ...prev, reportData: null, _ag_ui_thread_id: threadId }));
                    setIsReportOpen(false);
                    
                    // 3. Persist the cleared state on the backend database
                    try {
                      await fetch("/api/threads/state", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                          thread_id: threadId,
                          state: { reportData: null }
                        })
                      });
                      console.log("[FRONTEND RESET] Successfully persisted cleared reportData to Postgres.");
                    } catch (err) {
                      console.error("[FRONTEND RESET] Failed to persist cleared reportData:", err);
                    }
                  }
                }}
                className="px-3 py-2 border border-red-500/30 hover:bg-red-500/10 text-red-400 text-xs font-semibold rounded-lg transition-colors"
              >
                Reset Report
              </button>
              
              <button 
                onClick={() => {
                  if (sidebarStatesRef.current) {
                    setIsHistoryBarCollapsed(sidebarStatesRef.current.historyCollapsed);
                    setOpen(sidebarStatesRef.current.copilotOpen);
                    sidebarStatesRef.current = null;
                  }
                  setIsReportOpen(false);
                }}
                className="p-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors"
              >
                ✕
              </button>
            </div>
          </div>

          {/* Document Viewport */}
          <div id="print-modal-viewport" className="flex-1 pt-24 pb-20 px-4 overflow-y-auto bg-gray-950/40 flex flex-col items-center space-y-8 no-print-viewport-bg">
            {(() => {
              let pageNum = 2; // Executive Summary is Page 2
              const hasTakeaways = state.reportData.strategic_takeaways && state.reportData.strategic_takeaways.length > 0;
              const hasIndustry = !!state.reportData.industry_comparison;
              const hasAction = state.reportData.action_plan && state.reportData.action_plan.length > 0;
              const hasPlaybook = !!state.reportData.sales_playbook;
              const hasThreats = state.reportData.competitive_threats && state.reportData.competitive_threats.length > 0;

              const takeawaysPageNum = hasTakeaways ? ++pageNum : 0;
              const industryPageNum = hasIndustry ? ++pageNum : 0;
              const actionPageNum = hasAction ? ++pageNum : 0;
              const playbookPageNum = hasPlaybook ? ++pageNum : 0;
              const threatsPageNum = hasThreats ? ++pageNum : 0;

              return (
                <>
                  {/* PAGE 1: COVER PAGE */}
                  <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                    {/* Decorative Top Header Band */}
                    <div className="w-full h-2 bg-indigo-600 rounded-full"></div>
                    
                    <div className="flex-grow flex flex-col justify-start pt-24 pb-12 gap-8">
                      <h1 className="text-3xl font-extrabold text-gray-900 leading-tight uppercase tracking-wide">
                        {state.reportData.title}
                      </h1>
                      <p className="text-lg font-medium text-gray-500 border-l-4 border-indigo-500 pl-4">
                        {state.reportData.subtitle}
                      </p>
                      
                      <div className="mt-12 max-w-md">
                        <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-3">Synthesis Metadata</h3>
                        <div className="grid grid-cols-2 gap-y-2 border-t border-gray-100 pt-3 text-xs">
                          <span className="font-semibold text-gray-500">Prepared By:</span>
                          <span className="text-gray-900">{user?.name || "Sales Representative"}</span>
                          
                          <span className="font-semibold text-gray-500">Prepared For:</span>
                          <span className="text-gray-900">Sales & Marketing Team</span>
                          
                          <span className="font-semibold text-gray-500">Synthesis Date:</span>
                          <span className="text-gray-900">{new Date(state.reportData.timestamp).toLocaleDateString()}</span>
                          
                          <span className="font-semibold text-gray-500">Classification:</span>
                          <span className="text-gray-900 font-bold text-indigo-600 uppercase tracking-wider">Confidential / Internal Use</span>
                        </div>
                      </div>

                      {/* Premium Executive Summary Prologue Card */}
                      <div className="mt-8 border-t border-indigo-100 pt-6 max-w-xl">
                        <h3 className="text-xs font-bold text-indigo-600 uppercase tracking-wider mb-2.5">Executive Synopsis & Highlights</h3>
                        <div className="text-3xs text-gray-600 leading-relaxed font-normal bg-indigo-50/30 border border-indigo-100/20 p-5 rounded-2xl shadow-sm">
                          {state.reportData.executive_summary && state.reportData.executive_summary.length > 320 
                            ? state.reportData.executive_summary.slice(0, 317) + "..." 
                            : state.reportData.executive_summary}
                        </div>
                      </div>
                    </div>
                    
                    {/* Cover Footer */}
                    <div className="print-footer border-t border-gray-100 pt-6 flex justify-between items-center text-3xs text-gray-400 uppercase tracking-wider">
                      <span>Powered by DramaIQ</span>
                      <span>Confidential © 2026</span>
                    </div>
                  </div>

                  {/* PAGE 2: EXECUTIVE SUMMARY */}
                  <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                    <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                      <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">I. Executive Insights & Synthesis</span>
                      <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                    </div>
                    
                    <div className="flex-grow py-8 overflow-hidden flex flex-col justify-start gap-6">
                      <div className="bg-indigo-50/50 border-l-4 border-indigo-500 p-6 rounded-r-xl mb-6">
                        <h2 className="text-xs font-extrabold text-indigo-900 uppercase tracking-wider mb-3 flex items-center">
                          <span className="mr-1.5 text-sm">💡</span> Market Intelligence Synthesis
                        </h2>
                        <div className="text-xs text-gray-800 leading-relaxed prose prose-sm max-w-none">
                          <ReactMarkdown
                            components={{
                              p: ({node, ...props}) => <p className="mb-2" {...props} />,
                              strong: ({node, ...props}) => <strong className="font-bold text-indigo-950" {...props} />,
                              ul: ({node, ...props}) => <ul className="list-disc pl-4 mb-2 space-y-1" {...props} />,
                              li: ({node, ...props}) => <li className="text-xs text-gray-700" {...props} />
                            }}
                          >
                            {state.reportData.executive_summary}
                          </ReactMarkdown>
                        </div>
                      </div>
                      
                      {/* Sales Rep Playbook Block */}
                      <div className="border border-amber-100 bg-amber-50/30 rounded-xl p-5">
                        <h3 className="text-xs font-bold text-amber-800 uppercase tracking-wider mb-2 flex items-center">
                          <span className="mr-1 text-sm">🤝</span> Sales Playbook & Pitch Guidelines
                        </h3>
                        <p className="text-3xs text-amber-950 leading-relaxed">
                          This report is designed for immediate use in client-facing presentations. Reps should use the charts on the following pages to back up creative proposals with hard data. Highlight the key regional trends and creative attribute CPI benchmarks to build instant trust and justify recommended media spend budgets.
                        </p>
                      </div>
                    </div>
                    
                    {/* Page Footer */}
                    <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                      <span>DramaIQ Intelligence Suite</span>
                      <span>Page 2</span>
                    </div>
                  </div>

                  {/* PAGE 3: STRATEGIC TAKEAWAYS */}
                  {hasTakeaways && (
                    <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                      <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                        <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">II. Key Strategic Takeaways</span>
                        <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                      </div>
                      
                      <div className="flex-grow py-8 flex flex-col justify-start gap-6">
                        <h2 className="text-lg font-bold text-gray-900 mb-6 border-b border-gray-150 pb-2 flex items-center">
                          <span className="mr-2">🎯</span> Core Marketing Directives
                        </h2>
                        <div className="space-y-4">
                          {state.reportData.strategic_takeaways.map((item: string, idx: number) => (
                            <div key={idx} className="flex items-start space-x-3 p-4 rounded-xl border border-indigo-50/50 bg-indigo-50/10 hover:bg-indigo-50/20 transition-colors">
                              <span className="flex items-center justify-center w-5 h-5 rounded-full bg-indigo-100 text-indigo-600 text-xs font-bold mt-0.5">
                                {idx + 1}
                              </span>
                              <p className="text-xs text-gray-800 leading-relaxed">{item}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                      
                      {/* Page Footer */}
                      <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                        <span>DramaIQ Intelligence Suite</span>
                        <span>Page {takeawaysPageNum}</span>
                      </div>
                    </div>
                  )}

                  {/* PAGE 4: INDUSTRY POSITIONING */}
                  {hasIndustry && (
                    <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                      <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                        <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">III. Market Benchmarking</span>
                        <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                      </div>
                      
                      <div className="flex-grow py-8 flex flex-col justify-start gap-6">
                        <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center">
                          <span className="mr-2">📊</span> Competitor & Market Alignment
                        </h2>
                        <div className="bg-slate-50 border border-slate-100 rounded-xl p-6 text-xs text-gray-800 leading-relaxed prose prose-sm max-w-none">
                          <ReactMarkdown
                            components={{
                              p: ({node, ...props}) => <p className="mb-2" {...props} />,
                              strong: ({node, ...props}) => <strong className="font-bold text-slate-950" {...props} />
                            }}
                          >
                            {state.reportData.industry_comparison}
                          </ReactMarkdown>
                        </div>
                      </div>
                      
                      {/* Page Footer */}
                      <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                        <span>DramaIQ Intelligence Suite</span>
                        <span>Page {industryPageNum}</span>
                      </div>
                    </div>
                  )}

                  {/* PAGE 5: ACTION PLAN ROADMAP */}
                  {hasAction && (
                    <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                      <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                        <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">IV. Campaign Action Plan</span>
                        <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                      </div>
                      
                      <div className="flex-grow py-8 flex flex-col justify-start gap-6">
                        <h2 className="text-lg font-bold text-gray-900 mb-6 flex items-center">
                          <span className="mr-2">🚀</span> 90-Day Strategic Roadmap
                        </h2>
                        <div className="space-y-6 relative before:absolute before:inset-0 before:left-6 before:h-full before:w-0.5 before:bg-indigo-100">
                          {state.reportData.action_plan.map((action: string, idx: number) => {
                            const phases = ["PHASE 1: NEXT 30 DAYS", "PHASE 2: NEXT 60 DAYS", "PHASE 3: NEXT 90 DAYS"];
                            return (
                              <div key={idx} className="flex items-start space-x-4 relative z-10">
                                <div className="flex items-center justify-center w-12 h-12 rounded-full bg-white border-4 border-indigo-50 font-bold text-xs text-indigo-600 shadow-sm">
                                  {idx + 1}
                                </div>
                                <div className="flex-1 bg-white border border-gray-100 shadow-sm rounded-xl p-4">
                                  <span className="text-3xs font-extrabold text-indigo-600 block mb-1 tracking-widest">
                                    {phases[idx] || `STAGE ${idx + 1}`}
                                  </span>
                                  <p className="text-xs text-gray-700 leading-relaxed">{action}</p>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                      
                      {/* Page Footer */}
                      <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                        <span>DramaIQ Intelligence Suite</span>
                        <span>Page {actionPageNum}</span>
                      </div>
                    </div>
                  )}

                  {/* PAGE 6: SALES REPRESENTATIVE PLAYBOOK */}
                  {hasPlaybook && (
                    <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                      <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                        <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">V. Rep Playbook & Script Pitch</span>
                        <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                      </div>
                      
                      <div className="flex-grow py-8 flex flex-col justify-start gap-6">
                        <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center">
                          <span className="mr-2">🤝</span> Custom Talking Points & Pitch Scripts
                        </h2>
                        <div className="bg-gradient-to-br from-slate-50 to-indigo-50/20 border border-slate-100 rounded-2xl p-6 text-xs text-gray-800 leading-relaxed prose prose-sm max-w-none shadow-inner overflow-hidden">
                          <ReactMarkdown
                            components={{
                              p: ({node, ...props}) => <p className="mb-3" {...props} />,
                              strong: ({node, ...props}) => <strong className="font-extrabold text-indigo-950" {...props} />,
                              h3: ({node, ...props}) => <h3 className="text-xs font-extrabold text-indigo-800 uppercase tracking-wider mt-4 mb-2" {...props} />,
                              ul: ({node, ...props}) => <ul className="list-disc pl-5 mb-3 space-y-1" {...props} />,
                              li: ({node, ...props}) => <li className="text-xs text-gray-700" {...props} />
                            }}
                          >
                            {state.reportData.sales_playbook}
                          </ReactMarkdown>
                        </div>
                      </div>
                      
                      {/* Page Footer */}
                      <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                        <span>DramaIQ Intelligence Suite</span>
                        <span>Page {playbookPageNum}</span>
                      </div>
                    </div>
                  )}

                  {/* PAGE 7: COMPETITIVE SATURATION & THREATS */}
                  {hasThreats && (
                    <div className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                      <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                        <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">VI. Market Saturation & Risk Analysis</span>
                        <span className="text-3xs text-gray-400 uppercase tracking-widest">DramaIQ AI</span>
                      </div>
                      
                      <div className="flex-grow py-8 flex flex-col justify-start gap-6">
                        <h2 className="text-lg font-bold text-gray-900 mb-6 flex items-center">
                          <span className="mr-2">⚠️</span> Saturated Themes & Creative Pitfalls
                        </h2>
                        <div className="space-y-4">
                          {state.reportData.competitive_threats.map((threat: string, idx: number) => (
                            <div key={idx} className="flex items-start space-x-3.5 p-4 rounded-xl border border-red-100 bg-red-50/10">
                              <span className="flex items-center justify-center w-5 h-5 rounded-full bg-red-100 text-red-600 text-xs font-bold mt-0.5 flex-shrink-0">
                                {idx + 1}
                              </span>
                              <p className="text-xs text-gray-800 leading-relaxed">{threat}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                      
                      {/* Page Footer */}
                      <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                        <span>DramaIQ Intelligence Suite</span>
                        <span>Page {threatsPageNum}</span>
                      </div>
                    </div>
                  )}

                  {/* PAGES 8+: DYNAMIC CHART SECTIONS */}
                  {canvasWidgets
                    .filter((widget: any) => {
                      const selectedIds = state.reportData.selected_widget_ids || [];
                      const hasAnyMatch = selectedIds.some((id: string) => canvasWidgets.some((w: any) => w.id === id));
                      if (!hasAnyMatch || selectedIds.length === 0) {
                        return true;
                      }
                      return selectedIds.includes(widget.id);
                    })
                    .map((widget: any, idx: number) => {
                      const chartPageNum = ++pageNum;
                      let widgetTitle = "";
                      let salesGuidance = "";
                      
                      if (widget.type === 'trend') {
                        widgetTitle = `Trend Analysis: ${widget.data.country || 'Regional'}`;
                        salesGuidance = "Use this chart to show the client which drama themes and plot elements are experiencing the highest user demand in this market. Pitch creative briefs that directly leverage these popular hooks.";
                      } else if (widget.type === 'app_performance') {
                        widgetTitle = `App Performance: ${widget.data.target_app_name || widget.data.app_id || 'Selected App'}`;
                        salesGuidance = "Perfect for performance-driven clients. Demonstrate which creative attributes drive the highest installs and retention, helping them optimize ad spend efficiency.";
                      } else if (widget.type === 'duration') {
                        widgetTitle = `Video Duration Performance Analysis`;
                        salesGuidance = "Use this to consult clients on optimal content formats. Show them exactly which episode durations hold viewer attention longest to reduce overall user churn.";
                      } else if (widget.type === 'trend_deep_dive') {
                        widgetTitle = `Trend Deep Dive Insights`;
                        salesGuidance = "Use these deep-dive correlations to design custom, tailored sponsorships or product placements. Explain to clients how different themes interact with viewer sentiments.";
                      }
                      
                      return (
                        <div key={`report-widget-${widget.id}`} className="print-page w-[210mm] h-[297mm] bg-white text-gray-900 shadow-2xl border border-gray-800/20 rounded-2xl p-16 flex flex-col justify-start gap-6 relative font-sans">
                          <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                            <span className="text-3xs font-extrabold text-indigo-600 uppercase tracking-widest">VII. Visual Analytics Insights</span>
                            <span className="text-3xs text-gray-400 uppercase tracking-widest">Section {idx + 1}</span>
                          </div>
                          
                          <div className="flex-grow py-6 flex flex-col justify-start gap-6 overflow-hidden">
                            <div>
                              <h2 className="text-sm font-bold text-gray-900 mb-1">{widgetTitle}</h2>
                              <p className="text-3xs text-gray-500 mb-4">Data-driven insight synthesis compiled by DramaIQ</p>
                            </div>
                            
                            {/* Render the chart naturally without any forced scaling or hard crop constraints */}
                            <div className="bg-white p-6 border border-gray-100 rounded-2xl w-full shadow-sm flex-grow flex items-center justify-center overflow-hidden">
                              <div className="w-full">
                                {widget.type === 'trend' && <TrendCanvasWidget data={widget.data} />}
                                {widget.type === 'app_performance' && <AppPerformanceCanvasWidget data={widget.data} />}
                                {widget.type === 'duration' && <DurationCanvasWidget data={widget.data} />}
                                {widget.type === 'trend_deep_dive' && <TrendDeepDiveCanvasWidget data={widget.data} isPrintMode={true} />}
                              </div>
                            </div>
                            
                            {/* Commercial Rep Insight Section */}
                            <div className="bg-gray-50 border border-gray-100 rounded-xl p-4">
                              <h4 className="text-3xs font-extrabold text-gray-700 uppercase tracking-wider mb-1">Sales Representative Insights</h4>
                              <p className="text-3xs text-gray-600 leading-relaxed">
                                {salesGuidance}
                              </p>
                            </div>
                          </div>
                          
                          {/* Page Footer */}
                          <div className="print-footer border-t border-gray-100 pt-4 flex justify-between items-center text-3xs text-gray-400">
                            <span>DramaIQ Intelligence Suite</span>
                            <span>Page {chartPageNum}</span>
                          </div>
                        </div>
                      );
                    })
                  }
                </>
              );
            })()}

          </div>
        </div>
      )}
    </div>
  );
}
