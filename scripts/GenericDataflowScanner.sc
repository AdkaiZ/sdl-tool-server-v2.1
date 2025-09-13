import io.shiftleft.semanticcpg.language._
import io.shiftleft.codepropertygraph.Cpg
import io.shiftleft.codepropertygraph.generated.nodes._
import java.nio.file.{Files, Paths}
import scala.util.{Try, Success, Failure}

/**
 * Joern通用数据流漏洞扫描插件
 *
 * 功能:
 * 1. 接收用户定义的 Source(污染源) 和 Sink(风险点).
 * 2. 分析从Source到Sink的数据流路径.
 * 3. 根据是否存在数据流路径评估漏洞风险等级.
 * 4. 生成标准化的JSON报告和用户友好的控制台摘要.
 *
 * 如何运行:
 * joern --script GenericDataflowScanner.sc --params "inputPath=<path/to/code>,outputPath=<path/to/report.json>,sinks=<sink_patterns>,sources=<source_patterns>,vulnerabilityName=<vuln_name>"
 *
 * 示例:
 * joern --script GenericDataflowScanner.sc --params "inputPath=my-java-app,outputPath=report.json,sinks=java.sql.Statement.execute.*,sources=javax.servlet.http.HttpServletRequest.getParameter,vulnerabilityName=SQL Injection"
 */
@main def main(
  inputPath: String,
  outputPath: String,
  sinks: String, // 以逗号分隔的Sink模式，例如 "method1,method2"
  sources: String, // 以逗号分隔的Source模式
  vulnerabilityName: String = "Custom Dataflow Vulnerability",
  vulnerabilityDescription: String = "检测到潜在的数据流漏洞。",
  debug: Boolean = false
): Unit = {

  // ========== 阶段一: 参数校验与准备 (Validation & Preparation) ==========
  if (debug) {
    println("[DEBUG] 插件启动，参数如下:")
    println(s"  - 目标代码路径 (inputPath): $inputPath")
    println(s"  - 报告输出路径 (outputPath): $outputPath")
    println(s"  - Sink点 (sinks): $sinks")
    println(s"  - Source点 (sources): $sources")
    println(s"  - 漏洞名称 (vulnerabilityName): $vulnerabilityName")
  }

  require(Files.exists(Paths.get(inputPath)), s"输入目录不存在: $inputPath")
  require(outputPath.endsWith(".json"), "输出文件必须是.json格式")
  require(sinks.nonEmpty, "Sink点参数不能为空")
  require(sources.nonEmpty, "Source点参数不能为空")

  // 动态构建正则表达式
  val sinkPattern = sinks.split(',').map(_.trim).filter(_.nonEmpty).mkString("|")
  val sourcePattern = sources.split(',').map(_.trim).filter(_.nonEmpty).mkString("|")

  if (debug) {
    println(s"[DEBUG] 解析后的Sink正则表达式: $sinkPattern")
    println(s"[DEBUG] 解析后的Source正则表达式: $sourcePattern")
  }

  // 加载或生成CPG
  Try(importCode(inputPath)) match {
    case Failure(e) =>
      System.err.println(s"[ERROR] 代码导入失败 (无法生成CPG): ${e.getMessage}")
      System.exit(1)
    case Success(_) =>
      if (debug) println("[DEBUG] CPG生成或加载成功")
  }

  // ========== 阶段二: 执行分析 (Execution) ==========

  // 1. 定义标准化的数据模型
  case class Vulnerability(
    vulnType: String,
    description: String,
    location: String,
    code: String,
    dataflow: List[String],
    severity: String
  )

  // 2. "三步分析法": Sink -> Source -> Dataflow
  if (debug) println("[DEBUG] 开始识别Sink点...")
  val sinkCalls = cpg.call.methodFullName(sinkPattern).l
  if (debug) println(s"[DEBUG] 发现 ${sinkCalls.size} 个匹配的Sink调用.")

  if (debug) println("[DEBUG] 开始定义Source点...")
  val sourceFlows = cpg.call.methodFullName(sourcePattern).map(c => c.argument)
  if (debug) println(s"[DEBUG] 发现 ${sourceFlows.size} 个匹配的Source数据流.")

  val vulnerableFlows = sinkCalls.flatMap { sinkCall =>
    if (debug) println(s"[DEBUG] 正在分析Sink: ${sinkCall.code} at ${sinkCall.location.filename}:${sinkCall.location.lineNumber}")

    // 追踪从Source到Sink的数据流
    val sourcePaths = sinkCall.argument.reachableByFlows(sourceFlows)

    val dataflowPaths = sourcePaths.map { path =>
        path.elements.map { element =>
            element match {
                case call: Call => s"方法调用: ${call.code} (${call.location.filename}:${call.location.lineNumber})"
                case ident: Identifier => s"变量: ${ident.name} (类型: ${ident.typeFullName})"
                case lit: Literal => s"字面量: ${lit.code}"
                case ret: Return => s"返回: 从 ${ret.method.name} 方法"
                case other => s"节点: ${other.label}"
            }
        }.mkString(" -> ")
    }.toList

    // ========== 阶段三: 评估 (Evaluation) ==========
    val severity = if (dataflowPaths.nonEmpty) "CRITICAL" else "WARNING"
    if (debug && dataflowPaths.nonEmpty) println(s"[DEBUG] 发现从Source到Sink的数据流!")

    Some(Vulnerability(
      vulnType = vulnerabilityName,
      description = vulnerabilityDescription,
      location = s"${sinkCall.location.filename}:${sinkCall.location.lineNumber}",
      code = sinkCall.code,
      dataflow = dataflowPaths.take(5), // 为保持报告简洁，最多显示5条路径
      severity = severity
    ))
  }

  // ========== 阶段四: 报告 (Reporting) ==========

  // 1. 生成JSON报告 (机器可读)
  val jsonReport = ujson.Obj(
    "meta" -> ujson.Obj(
      "timestamp" -> java.time.Instant.now.toString,
      "target" -> inputPath,
      "vulnerabilityType" -> vulnerabilityName,
      "parameters" -> ujson.Obj(
          "sinks" -> sinks,
          "sources" -> sources
      )
    ),
    "findings" -> vulnerableFlows.map { v =>
      ujson.Obj(
        "location" -> v.location,
        "severity" -> v.severity,
        "evidence" -> v.code,
        "dataflow_paths" -> v.dataflow,
        "description" -> v.description
      )
    }
  )

  Try(Files.write(Paths.get(outputPath), ujson.write(jsonReport, indent = 2).getBytes("UTF-8"))) match {
      case Success(_) => println(s"[INFO] 报告已成功写入: $outputPath")
      case Failure(e) => System.err.println(s"[ERROR] 写入报告失败: ${e.getMessage}")
  }

  // 2. 控制台输出摘要 (人工可读)
  println(
    s"""
    |=== Joern通用数据流扫描结果 ===
    |目标项目: $inputPath
    |漏洞类型: $vulnerabilityName
    |--------------------------------------------------
    |检测到潜在漏洞点: ${vulnerableFlows.size}处
    |严重级别分布:
    |  - CRITICAL: ${vulnerableFlows.count(_.severity == "CRITICAL")} (已确认数据来自定义的Source)
    |  - WARNING:  ${vulnerableFlows.count(_.severity == "WARNING")} (未发现从Source到Sink的数据流, 需人工审计)
    |--------------------------------------------------
    |报告已保存至: $outputPath
    |""".stripMargin)

  if (debug) {
    println("\n[DEBUG] 详细漏洞点列表:")
    vulnerableFlows.foreach { v =>
      println(s"-----------------------------------------")
      println(s"等级: ${v.severity}")
      println(s"文件: ${v.location}")
      println(s"代码: ${v.code}")
      val flow = if (v.dataflow.isEmpty) " 无明确外部输入来源" else v.dataflow.mkString("\n        → ", "\n        → ", "")
      println(s"数据流追溯:${flow}")
    }
  }

  // 清理CPG以释放内存
  cpg.close()
  if (debug) println("[DEBUG] 插件执行完毕，CPG已关闭.")
}