# Build the paper with latexmk. All generated files go to build/.

LATEXMK ?= latexmk
OUTDIR  ?= build
MAIN    := paper

.PHONY: all clean

all: $(OUTDIR)/$(MAIN).pdf

$(OUTDIR)/$(MAIN).pdf: $(MAIN).tex $(wildcard sections/*.tex)
	$(LATEXMK) -pdf -interaction=nonstopmode -halt-on-error -outdir=$(OUTDIR) $(MAIN).tex

clean:
	rm -rf $(OUTDIR)
