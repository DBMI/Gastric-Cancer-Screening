rm(list=ls())
library(renv)
library(tidyverse)
root_path <- this.path::this.dir()
path <- str_replace(root_path, "Code$", "Tables/")
setwd(root_path)

library(gtsummary)
df1 <- read.csv(paste0(path, "ucsd_cohort.csv"))
# univariate_table <- tbl_summary(df1,by="Cohort", statistic = list(all_continuous() ~ "{mean} ({sd})")) |> add_p()
dfuni <- df1 %>%
  gtsummary::tbl_summary(
    by = Cohort,
    statistic = list(all_continuous() ~ "{mean} ({sd})")
  ) %>%
  gtsummary::add_p(
    test = list(RACE ~ "fisher.test"),
    test.args = list(RACE ~ list(simulate.p.value = TRUE, B = 10000))
  )

# Formatted Excel export (requires the 'huxtable' and 'openxlsx' packages)
library(huxtable)
library(openxlsx)
dfuni |>
  as_hux_xlsx(file = paste0(path, "univariate_table.xlsx"))