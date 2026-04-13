# =============================================================================
# Genomic Variant Statistical Analysis
# =============================================================================
# This script provides statistical analysis functions for processed variants.
# It is called by the Python r_analyzer.py consumer via rpy2.
#
# Functions:
#   - analyze_variants: Descriptive statistics and distributions
#   - test_gene_pathogenicity_association: Chi-square test for association
#
# Requirements:
#   - R >= 4.0
#   - jsonlite package: install.packages("jsonlite")
# =============================================================================

library(jsonlite)

# =============================================================================
# Main Analysis Function
# =============================================================================

#' Analyze a batch of processed genetic variants
#' 
#' Computes descriptive statistics, pathogenicity distribution, gene frequencies,
#' and risk score quartiles.
#'
#' @param variants_json JSON string containing array of processed variants
#' @return JSON string with comprehensive analysis results
#' 
#' @examples
#' # Called from Python via rpy2:
#' # result = r_analyze_variants(json.dumps(variants))
analyze_variants <- function(variants_json) {
  # Parse input JSON
  variants <- fromJSON(variants_json)
  
  # Handle empty input
  if (length(variants) == 0) {
    return(toJSON(list(error = "No variants to analyze"), auto_unbox = TRUE))
  }
  
  # Extract risk scores from variants
  risk_scores <- sapply(variants, function(v) {
    if (!is.null(v$risk_score)) as.numeric(v$risk_score) else 0.5
  })
  
  # Remove any NA values
  risk_scores <- risk_scores[!is.na(risk_scores)]
  
  # ==========================================================================
  # Summary Statistics
  # ==========================================================================
  summary_stats <- list(
    count = length(risk_scores),
    mean_risk = round(mean(risk_scores, na.rm = TRUE), 4),
    median_risk = round(median(risk_scores, na.rm = TRUE), 4),
    sd_risk = round(sd(risk_scores, na.rm = TRUE), 4),
    min_risk = round(min(risk_scores, na.rm = TRUE), 4),
    max_risk = round(max(risk_scores, na.rm = TRUE), 4),
    variance = round(var(risk_scores, na.rm = TRUE), 4),
    iqr = round(IQR(risk_scores, na.rm = TRUE), 4),
    high_risk_count = sum(risk_scores >= 0.8, na.rm = TRUE),
    moderate_risk_count = sum(risk_scores >= 0.5 & risk_scores < 0.8, na.rm = TRUE),
    low_risk_count = sum(risk_scores < 0.5, na.rm = TRUE),
    high_risk_percentage = round(mean(risk_scores >= 0.8, na.rm = TRUE) * 100, 2)
  )
  
  # ==========================================================================
  # Pathogenicity Class Distribution
  # ==========================================================================
  pathogenicity_classes <- sapply(variants, function(v) {
    if (!is.null(v$pathogenicity_class)) v$pathogenicity_class else "UNKNOWN"
  })
  
  path_table <- table(pathogenicity_classes)
  pathogenicity_distribution <- as.list(path_table)
  
  # Calculate percentages
  pathogenicity_percentages <- as.list(round(prop.table(path_table) * 100, 2))
  
  # ==========================================================================
  # Gene Frequency Analysis
  # ==========================================================================
  genes <- sapply(variants, function(v) {
    if (!is.null(v$gene_annotations) && !is.null(v$gene_annotations$symbol)) {
      v$gene_annotations$symbol
    } else {
      "UNKNOWN"
    }
  })
  
  gene_table <- sort(table(genes), decreasing = TRUE)
  top_genes <- as.list(head(gene_table, 10))
  
  # Unique gene count
  unique_gene_count <- length(unique(genes[genes != "UNKNOWN"]))
  
  # ==========================================================================
  # Oncogene Analysis
  # ==========================================================================
  is_oncogene <- sapply(variants, function(v) {
    if (!is.null(v$gene_annotations) && !is.null(v$gene_annotations$is_oncogene)) {
      v$gene_annotations$is_oncogene
    } else {
      FALSE
    }
  })
  
  oncogene_stats <- list(
    oncogene_variants = sum(is_oncogene, na.rm = TRUE),
    oncogene_percentage = round(mean(is_oncogene, na.rm = TRUE) * 100, 2)
  )
  
  # ==========================================================================
  # Risk Score Distribution
  # ==========================================================================
  quartiles <- quantile(risk_scores, probs = c(0.25, 0.5, 0.75), na.rm = TRUE)
  risk_quartiles <- list(
    Q1 = round(unname(quartiles[1]), 4),
    Q2 = round(unname(quartiles[2]), 4),  # Median
    Q3 = round(unname(quartiles[3]), 4)
  )
  
  # Deciles for more granular view
  deciles <- quantile(risk_scores, probs = seq(0.1, 0.9, 0.1), na.rm = TRUE)
  risk_deciles <- as.list(round(deciles, 4))
  
  # ==========================================================================
  # Compile Results
  # ==========================================================================
  results <- list(
    summary_statistics = summary_stats,
    pathogenicity_distribution = pathogenicity_distribution,
    pathogenicity_percentages = pathogenicity_percentages,
    top_genes = top_genes,
    unique_gene_count = unique_gene_count,
    oncogene_analysis = oncogene_stats,
    risk_quartiles = risk_quartiles,
    risk_deciles = risk_deciles,
    analysis_timestamp = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ"),
    analysis_method = "R"
  )
  
  return(toJSON(results, auto_unbox = TRUE, pretty = TRUE))
}

# =============================================================================
# Chi-Square Association Test
# =============================================================================

#' Test association between gene and pathogenicity classification
#' 
#' Performs a chi-square test of independence to determine if there is
#' a statistically significant association between genes and their
#' pathogenicity classifications.
#'
#' @param variants_json JSON string containing array of processed variants
#' @return JSON string with test results and interpretation
#' 
#' @examples
#' # result = r_test_association(json.dumps(variants))
test_gene_pathogenicity_association <- function(variants_json) {
  variants <- fromJSON(variants_json)
  
  # Extract genes and pathogenicity
  genes <- sapply(variants, function(v) {
    if (!is.null(v$gene_annotations) && !is.null(v$gene_annotations$symbol)) {
      v$gene_annotations$symbol
    } else {
      "UNKNOWN"
    }
  })
  
  pathogenicity <- sapply(variants, function(v) {
    if (!is.null(v$pathogenicity_class)) v$pathogenicity_class else "UNKNOWN"
  })
  
  # Check for sufficient categories
  unique_genes <- length(unique(genes))
  unique_paths <- length(unique(pathogenicity))
  
  if (unique_genes < 2 || unique_paths < 2) {
    return(toJSON(list(
      error = "Insufficient categories for chi-square test",
      genes_unique = unique_genes,
      pathogenicity_unique = unique_paths,
      minimum_required = 2
    ), auto_unbox = TRUE))
  }
  
  # Build contingency table
  contingency <- table(genes, pathogenicity)
  
  # Perform chi-square test with Monte Carlo simulation
  # (more robust for sparse tables)
  test_result <- tryCatch({
    chisq.test(contingency, simulate.p.value = TRUE, B = 2000)
  }, error = function(e) {
    list(error = paste("Chi-square test failed:", e$message))
  })
  
  # Handle error case
  if (is.list(test_result) && !is.null(test_result$error)) {
    return(toJSON(test_result, auto_unbox = TRUE))
  }
  
  # Determine significance level
  p_value <- test_result$p.value
  significance_level <- if (p_value < 0.001) {
    "highly significant (p < 0.001)"
  } else if (p_value < 0.01) {
    "very significant (p < 0.01)"
  } else if (p_value < 0.05) {
    "significant (p < 0.05)"
  } else if (p_value < 0.1) {
    "marginally significant (p < 0.1)"
  } else {
    "not significant (p >= 0.1)"
  }
  
  # Prepare results
  results <- list(
    test = "Chi-Square Test of Independence",
    method = "Monte Carlo simulation (2000 replicates)",
    statistic = round(unname(test_result$statistic), 4),
    p_value = round(p_value, 6),
    significance_level = significance_level,
    significant_at_0.05 = p_value < 0.05,
    interpretation = ifelse(
      p_value < 0.05,
      "There is a statistically significant association between gene and pathogenicity classification. Different genes show different patterns of pathogenicity.",
      "No statistically significant association detected between gene and pathogenicity classification. The pathogenicity distribution appears similar across genes."
    ),
    contingency_table_dimensions = list(
      genes = unique_genes,
      pathogenicity_classes = unique_paths
    ),
    analysis_timestamp = format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ"),
    analysis_method = "R"
  )
  
  return(toJSON(results, auto_unbox = TRUE, pretty = TRUE))
}

# =============================================================================
# Risk Score Distribution Test
# =============================================================================

#' Test if risk scores follow a normal distribution
#' 
#' Uses Shapiro-Wilk test to assess normality of risk score distribution.
#'
#' @param variants_json JSON string containing array of processed variants
#' @return JSON string with normality test results
test_risk_distribution <- function(variants_json) {
  variants <- fromJSON(variants_json)
  
  risk_scores <- sapply(variants, function(v) {
    if (!is.null(v$risk_score)) as.numeric(v$risk_score) else NA
  })
  
  risk_scores <- risk_scores[!is.na(risk_scores)]
  
  # Shapiro-Wilk test requires 3-5000 samples
  if (length(risk_scores) < 3) {
    return(toJSON(list(
      error = "Insufficient samples for normality test",
      count = length(risk_scores),
      minimum_required = 3
    ), auto_unbox = TRUE))
  }
  
  # Sample if too many (Shapiro-Wilk limit)
  if (length(risk_scores) > 5000) {
    risk_scores <- sample(risk_scores, 5000)
  }
  
  test_result <- shapiro.test(risk_scores)
  
  results <- list(
    test = "Shapiro-Wilk Normality Test",
    statistic = round(unname(test_result$statistic), 4),
    p_value = round(test_result$p.value, 6),
    is_normal = test_result$p.value > 0.05,
    interpretation = ifelse(
      test_result$p.value > 0.05,
      "Risk scores appear to follow a normal distribution",
      "Risk scores do not follow a normal distribution"
    ),
    sample_size = length(risk_scores),
    analysis_method = "R"
  )
  
  return(toJSON(results, auto_unbox = TRUE, pretty = TRUE))
}

# =============================================================================
# Utility: Print package info
# =============================================================================
cat("✓ R analysis functions loaded\n")
cat("  • analyze_variants()\n")
cat("  • test_gene_pathogenicity_association()\n")
cat("  • test_risk_distribution()\n")
