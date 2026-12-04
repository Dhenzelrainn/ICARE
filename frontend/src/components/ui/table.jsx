import { cn } from "cn"

function getTextAlignClass(textAlign) {
  if (textAlign === "left") return "text-left"
  if (textAlign === "right") return "text-right"
  return "text-center"
}

function getDensityClasses(density) {
  if (density === "compact") return "px-3 py-2"
  return "px-4 py-1"
}

function Table({
  className,
  containerProps,
  textAlign = "center",
  ...props
}) {
  const {
    className: containerClassName,
    ...tableContainerProps
  } = containerProps ?? {}

  return (
    <div
      data-slot="table-container"
      className={cn("relative w-full overflow-x-auto", containerClassName)}
      {...tableContainerProps}
    >
      <table
        data-slot="table"
        className={cn(
          "w-full table-auto caption-bottom text-sm",
          getTextAlignClass(textAlign),
          className,
        )}
        {...props}
      />
    </div>
  )
}

function TableHeader({
  className,
  ...props
}) {
  return (
    <thead
      data-slot="table-header"
      className={cn("[&_tr]:border-b", className)}
      {...props}
    />
  )
}

function TableBody({
  className,
  ...props
}) {
  return (
    <tbody
      data-slot="table-body"
      className={cn("[&_tr:last-child]:border-0", className)}
      {...props}
    />
  )
}

function TableFooter({
  className,
  ...props
}) {
  return (
    <tfoot
      data-slot="table-footer"
      className={cn(
        "border-t bg-muted/50 font-medium [&>tr]:last:border-b-0",
        className
      )}
      {...props}
    />
  )
}

function TableRow({
  className,
  ...props
}) {
  return (
    <tr
      data-slot="table-row"
      className={cn(
        "h-[54px] border-b transition-colors hover:bg-muted/50 has-aria-expanded:bg-muted/50 data-[state=selected]:bg-muted",
        className
      )}
      {...props}
    />
  )
}

function TableHead({
  className,
  density = "default",
  textAlign = "center",
  ...props
}) {
  return (
    <th
      data-slot="table-head"
      className={cn(
        getDensityClasses(density),
        getTextAlignClass(textAlign),
        "align-middle font-medium whitespace-nowrap text-foreground [&:has([role=checkbox])]:pr-0",
        className
      )}
      {...props}
    />
  )
}

function TableCell({
  className,
  density = "default",
  textAlign = "center",
  ...props
}) {
  return (
    <td
      data-slot="table-cell"
      className={cn(
        getDensityClasses(density),
        getTextAlignClass(textAlign),
        "align-middle [&:has([role=checkbox])]:pr-0",
        className
      )}
      {...props}
    />
  )
}

function TableCaption({
  className,
  ...props
}) {
  return (
    <caption
      data-slot="table-caption"
      className={cn("mt-4 text-sm text-muted-foreground", className)}
      {...props}
    />
  )
}

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
}
